#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdatomic.h>
#include <time.h>

static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static void pin(int c){cpu_set_t s;CPU_ZERO(&s);CPU_SET(c,&s);pthread_setaffinity_np(pthread_self(),sizeof s,&s);}

static _Alignas(64) atomic_int flag;
static atomic_int go;
#define ROUNDS 200000

static void *pong(void *a){pin(*(int*)a);while(!atomic_load(&go));
  for(int i=0;i<ROUNDS;i++){while(atomic_load_explicit(&flag,memory_order_acquire)!=1);atomic_store_explicit(&flag,0,memory_order_release);}return 0;}
static double pingpong(int a,int b){pthread_t t;atomic_store(&flag,0);atomic_store(&go,0);pthread_create(&t,0,pong,&b);pin(a);
  atomic_store(&go,1);double s=now();for(int i=0;i<ROUNDS;i++){atomic_store_explicit(&flag,1,memory_order_release);while(atomic_load_explicit(&flag,memory_order_acquire)!=0);}
  double e=now();pthread_join(t,0);return (e-s)/ROUNDS/2*1e9;}

typedef struct{int cpu;double secs;}W;
static atomic_int ready;
static void *burn(void *p){W*w=p;pin(w->cpu);atomic_fetch_add(&ready,1);while(atomic_load(&ready)<2);
  double s=now();volatile double r;double x0=1,x1=1.1,x2=1.2,x3=1.3,x4=1.4,x5=1.5,x6=1.6,x7=1.7,m=1.0000001;
  for(long i=0;i<200000000;i++){x0*=m;x1*=m;x2*=m;x3*=m;x4*=m;x5*=m;x6*=m;x7*=m;}
  r=x0+x1+x2+x3+x4+x5+x6+x7;(void)r;w->secs=now()-s;return 0;}
static double pair_burn(int a,int b){pthread_t t[2];W w[2]={{a,0},{b,0}};atomic_store(&ready,0);
  for(int i=0;i<2;i++)pthread_create(&t[i],0,burn,&w[i]);for(int i=0;i<2;i++)pthread_join(t[i],0);return w[0].secs;}

int main(int argc,char**argv){int n=atoi(argv[1]);int ref=argc>2?atoi(argv[2]):0;
  W solo={ref,0};atomic_store(&ready,1);burn(&solo);double base=solo.secs;
  printf("solo %.4f\n",base);
  for(int j=0;j<n;j++){if(j==ref)continue;double lat=pingpong(ref,j);double s=pair_burn(ref,j);
    printf("cpu %d lat_ns %.1f burn_ratio %.3f\n",j,lat,s/base);fflush(stdout);}
  return 0;}
