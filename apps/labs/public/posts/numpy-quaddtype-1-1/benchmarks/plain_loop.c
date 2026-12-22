#include <sleefquad.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
/* Same algorithm as numpy-quaddtype's quad_dot_naive fallback: one fused
   multiply-add (Sleef_fmaq1_u05) per term, row of A against column of B. */
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
int main(int argc,char**argv){
  int n=atoi(argv[1]); int reps=argc>2?atoi(argv[2]):1;
  Sleef_quad *A=malloc(sizeof(Sleef_quad)*n*n),*B=malloc(sizeof(Sleef_quad)*n*n),*C=malloc(sizeof(Sleef_quad)*n*n);
  srand(1); for(int i=0;i<n*n;i++){A[i]=Sleef_cast_from_doubleq1(rand()/(double)RAND_MAX*2-1);B[i]=Sleef_cast_from_doubleq1(rand()/(double)RAND_MAX*2-1);}
  double best=1e30;
  for(int r=0;r<reps;r++){
    double s=now();
    for(int i=0;i<n;i++)for(int j=0;j<n;j++){
      Sleef_quad sum=Sleef_cast_from_doubleq1(0.0);
      for(int k=0;k<n;k++) sum=Sleef_fmaq1_u05(A[i*n+k],B[k*n+j],sum);
      C[i*n+j]=sum;}
    double t=now()-s; if(t<best)best=t;}
  printf("%d %.6f %.3f\n",n,best,2.0*n*n*(double)n/best/1e6);
  return (int)Sleef_cast_to_doubleq1(C[0])==12345;
}
