// POSIX bindings for the single-threaded Blood event loop. No app protocol here.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>
#include <limits.h>
extern char **environ;
typedef struct { pid_t pid; int in, out, err; } Child;
static Child children[8];
static volatile sig_atomic_t pending;
static struct termios saved;
static int raw;
static void on_signal(int n) { pending = n; }
static void closefd(int *p) { if (*p>=0) close(*p); *p=-1; }
static void nonblock(int fd) { fcntl(fd,F_SETFL,fcntl(fd,F_GETFL)|O_NONBLOCK); }
static void cloexec(int fd) { fcntl(fd,F_SETFD,FD_CLOEXEC); }
uint64_t pb_now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return t.tv_sec*1000ULL+t.tv_nsec/1000000;
}
int pb_signal(void) { int n=pending; pending=0; return n; }
int pb_tty(void) { return isatty(0) && isatty(1); }
int pb_isout(void) { return isatty(1); }
int pb_isin(void) { return isatty(0); }
int pb_size(int which) {
    struct winsize s;
    if(ioctl(1,TIOCGWINSZ,&s)<0 || !s.ws_col || !s.ws_row) return which ? 24 : 80;
    return which ? s.ws_row : s.ws_col;
}
int pb_term(int enable) {
    if (raw==enable) return 0;
    if (enable) {
        if (tcgetattr(0,&saved)) return -1;
        struct termios t=saved;
        cfmakeraw(&t);
        t.c_oflag|=OPOST;
        if (tcsetattr(0,TCSANOW,&t)) return -1;
    } else if (tcsetattr(0,TCSANOW,&saved)) return -1;
    // Darwin sets PENDIN on raw -> canonical. Let the line discipline
    // re-evaluate queued input before control returns to the shell.
    if (!enable) { int count; (void)ioctl(0,FIONREAD,&count); }
    raw=enable;
    return 0;
}
void pb_suspend(void) { raise(SIGSTOP); }
void pb_stop(int k) {
    if(k<1 || k>=8) return;
    Child *c=&children[k];
    if(!c->pid) return;
    closefd(&c->in); closefd(&c->out); closefd(&c->err);
    kill(-c->pid,SIGTERM);
    // Keep the leader unreaped until descendants have also been signalled.
    usleep(15000);
    kill(-c->pid,SIGKILL);
    while(waitpid(c->pid,NULL,0)<0 && errno==EINTR) {}
    c->pid=0;
}
static void cleanup(void) {
    if(raw) {
        const char *s="\033[0m\033[?25h\033[<u\033[?2004l\033[?1002l\033[?1006l\033[?1049l";
        write(1,s,strlen(s)); pb_term(0);
    }
    for(int i=1;i<8;i++) pb_stop(i);
}
void pb_init(void) {
    struct sigaction s={0}; s.sa_handler=on_signal; sigemptyset(&s.sa_mask);
    sigaction(SIGINT,&s,NULL); sigaction(SIGHUP,&s,NULL); sigaction(SIGTERM,&s,NULL);
    sigaction(SIGTSTP,&s,NULL); signal(SIGPIPE,SIG_IGN);
    atexit(cleanup);
}
int pb_cwd(char *buf, size_t n) { return getcwd(buf,n) ? (int)strlen(buf) : -1; }
int pb_wait(int ms,int input) {
    struct pollfd fds[22]; int n=0;
    if(input) fds[n++]=(struct pollfd){0,POLLIN,0};
    for(int i=1;i<8;i++) if(children[i].pid) {
        fds[n++]=(struct pollfd){children[i].out,POLLIN,0};
        fds[n++]=(struct pollfd){children[i].err,POLLIN,0};
    }
    if(pending) return 0;
    return poll(fds,n,ms);
}
// NUL-separated arguments, never re-parsed by a shell. Mode 1 inherits the TTY.
// Mode 2 removes API credential overrides from a subscription client.
int pb_spawn(int k, const char *list,size_t n,int mode) {
    if(k<1 || k>=8 || !n || n>8388608 || children[k].pid) return -1;
    char *copy=malloc(n+1),*args[128];
    if(!copy) return -1;
    memcpy(copy,list,n); copy[n]=0;
    size_t a=0;
    for(size_t j=0;j<n;j+=strlen(copy+j)+1) {
        if(a>=127){free(copy);return -1;}
        args[a++]=copy+j;
    }
    args[a]=NULL;
    int fd[6]={-1,-1,-1,-1,-1,-1},rc=-1;
    posix_spawn_file_actions_t fa;
    posix_spawn_file_actions_init(&fa);
    posix_spawnattr_t attr;
    posix_spawnattr_init(&attr);
    sigset_t set; sigemptyset(&set);sigaddset(&set,SIGPIPE);
    posix_spawnattr_setsigdefault(&attr,&set);
    short flags=POSIX_SPAWN_SETSIGDEF;
    if(!(mode&1)){
        for(int i=0;i<6;i+=2) {
            if(pipe(fd+i)) goto done;
            cloexec(fd[i]); cloexec(fd[i+1]);
        }
        posix_spawn_file_actions_adddup2(&fa,fd[0],0);
        posix_spawn_file_actions_adddup2(&fa,fd[3],1);
        posix_spawn_file_actions_adddup2(&fa,fd[5],2);
        flags|=POSIX_SPAWN_SETPGROUP;
        posix_spawnattr_setpgroup(&attr,0);
    }
    posix_spawnattr_setflags(&attr,flags);
    char **env=environ,**filtered=NULL;
    if(mode&2) {
        size_t count=0,used=0; while(environ[count]) count++;
        filtered=calloc(count+1,sizeof(char*)); if(!filtered) goto done;
        for(size_t i=0;i<count;i++){
            const char *item=environ[i];
            if(strncmp(item,"OPENAI_API_KEY=",15) && strncmp(item,"CODEX_API_KEY=",14)
               && strncmp(item,"OPENAI_BASE_URL=",16) && strncmp(item,"CODEX_ACCESS_TOKEN=",19))
                filtered[used++]=environ[i];
        }
        env=filtered;
    }
    pid_t pid;
    int e=posix_spawnp(&pid,args[0],&fa,&attr,args,env);
    free(filtered);
    if(e){rc=-e;goto done;}
    rc=0;
    if(mode&1){
        int status=0;
        while(waitpid(pid,&status,0)<0 && errno==EINTR){}
        rc=WIFEXITED(status)?WEXITSTATUS(status):128+WTERMSIG(status);
    } else {
        children[k]=(Child){pid,fd[1],fd[2],fd[4]};
        nonblock(fd[1]); nonblock(fd[2]); nonblock(fd[4]);
        fd[1]=fd[2]=fd[4]=-1;
    }
done:
    for(int i=0;i<6;i++) closefd(fd+i);
    posix_spawn_file_actions_destroy(&fa); posix_spawnattr_destroy(&attr); free(copy);
    return rc;
}
int pb_send(int k,const char *s,size_t n) {
    if(k<1 || k>=8 || !children[k].pid || children[k].in<0) return -1;
    int fd=children[k].in;
    if(!n){ closefd(&children[k].in);return 0; }
    uint64_t end=pb_now()+10000;
    while(n){
        ssize_t r=write(fd,s,n);
        if(r>0){s+=r;n-=r;continue;}
        if((errno!=EAGAIN && errno!=EINTR)||pending||pb_now()>end) return -1;
        struct pollfd p={fd,POLLOUT,0};poll(&p,1,20);
    }
    return 0;
}
int pb_read(int k,int err,char *buf,size_t cap) {
    if(k<0 || k>=8 || (k && !children[k].pid)) return -1;
    int *p=err?&children[k].err:&children[k].out;
    int fd=k?*p:0;
    if(fd<0) return -1;
    if(!k){struct pollfd f={0,POLLIN,0};if(poll(&f,1,0)<=0)return 0;}
    ssize_t n=read(fd,buf,cap);
    if(n>0) return (int)n;
    if(n<0 && (errno==EINTR || errno==EAGAIN))return 0;
    if(k)closefd(p);
    return -1;
}
int pb_status(int k) {
    if(k<1 || k>=8 || !children[k].pid) return -2;
    Child *c=&children[k]; int status;
    if(c->out>=0 || c->err>=0) return -1;
    if(waitpid(c->pid,&status,WNOHANG)<=0)return -1;
    closefd(&c->in);
    c->pid=0;
    return WIFEXITED(status)?WEXITSTATUS(status):128+WTERMSIG(status);
}
// Resolve one component at a time under the current directory. File descriptors
// anchor reads and the final rename even if an ancestor is swapped for a symlink.
static int parent_fd(const char *name,size_t len,char *leaf,int create) {
    if(!len || name[0]=='/' || len>=PATH_MAX || memchr(name,0,len)) return -1;
    int d=open(".",O_RDONLY|O_DIRECTORY|O_CLOEXEC);
    while(d>=0) {
        const char *sep=memchr(name,'/',len);
        size_t n=sep?(size_t)(sep-name):len;
        if(!n || n>NAME_MAX) break;
        memcpy(leaf,name,n); leaf[n]=0;
        if(!strcmp(leaf,".") || !strcmp(leaf,".."))break;
        if(!sep) return d;
        int sub=openat(d,leaf,O_RDONLY|O_NOFOLLOW|O_DIRECTORY|O_CLOEXEC);
        if(sub<0 && create && errno==ENOENT && mkdirat(d,leaf,0755)==0)
            sub=openat(d,leaf,O_RDONLY|O_NOFOLLOW|O_DIRECTORY|O_CLOEXEC);
        close(d);d=sub;
        name=sep+1;len-=n+1;
    }
    if(d>=0)close(d);
    return -1;
}
int pb_file(const char *name,size_t n,char *buf,size_t size) {
    char leaf[NAME_MAX+1];
    int d=parent_fd(name,n,leaf,0);
    if(d<0)return -1;
    int fd=openat(d,leaf,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    close(d);
    if(fd<0)return -1;
    struct stat st;
    int r=-1;
    if(fstat(fd,&st) || !S_ISREG(st.st_mode)) goto done;
    if(st.st_size<0 || (uint64_t)st.st_size>size){r=-2;goto done;}
    r=0;
    while(r<st.st_size){
        ssize_t got=read(fd,buf+r,st.st_size-r);
        if(got<=0){r=-1;break;}
        r+=(int)got;
    }
done:
    close(fd);
    return r;
}
int pb_replace(const char *name,size_t len,const char *data,size_t n,
               const char *before,size_t prev,int compare) {
    char leaf[NAME_MAX+1],tmp[64];
    int d=parent_fd(name,len,leaf,!compare);
    if(d<0)return -1;
    int rc=-1,fd=-1;struct stat st;
    int exists=fstatat(d,leaf,&st,AT_SYMLINK_NOFOLLOW)==0;
    if((exists && !S_ISREG(st.st_mode)) || (!exists && (compare||errno!=ENOENT))) goto done;
    snprintf(tmp,sizeof tmp,".pb-%d-%08x",getpid(),arc4random());
    fd=openat(d,tmp,O_WRONLY|O_CLOEXEC|O_CREAT|O_EXCL,0600);
    if(fd<0)goto done;
    while(n) {
        ssize_t w=write(fd,data,n);
        if(w<=0)goto done;
        data+=w;n-=w;
    }
    if(exists && fchmod(fd,st.st_mode&0777))goto done;
    if(fsync(fd))goto done;
    if(compare) {
        int old=openat(d,leaf,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
        if(old<0)goto done;
        char block[8192]; ssize_t got;
        int ok=fstat(old,&st)==0 && S_ISREG(st.st_mode) && (uint64_t)st.st_size==prev;
        while(ok && prev) {
            got=read(old,block,prev>sizeof block?sizeof block:prev);
            if(got<=0 || memcmp(block,before,got)){ok=0;break;}
            before+=got;prev-=got;
        }
        close(old);
        if(!ok){rc=-2;goto done;}
    }
    if(renameat(d,tmp,d,leaf)==0) { fsync(d);rc=0; }
done:
    if(fd>=0){close(fd);if(rc)unlinkat(d,tmp,0);}
    close(d);
    return rc;
}
uint64_t pb_nonce(void) { uint64_t r; arc4random_buf(&r,sizeof r); return r; }
int pb_lock(const char *name,size_t len) {
    if(!len||len>=PATH_MAX||memchr(name,0,len))return -1;
    char file[PATH_MAX];memcpy(file,name,len);file[len]=0;
    int f=open(file,O_RDWR|O_CREAT|O_CLOEXEC|O_NOFOLLOW,0600);
    if(f>=0 && flock(f,LOCK_EX|LOCK_NB)<0){close(f);return -1;}
    return f;
}
void pb_unlock(int f) { if(f>=0) close(f); }
