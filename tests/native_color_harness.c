/* The preview generator runs precisely the on-device C decoder/paint/PNG code. */
#include <stdlib.h>
#include <dlfcn.h>
#include <string.h>
#include <assert.h>
#include "../mods/native_id6.c"
int main(int argc,char **argv){
    /* Every paint channel remains monotone across the full grayscale ramp. */
    for(unsigned c=1;c<10;c++){
        unsigned char previous[3]={0,0,0};
        for(int l=0;l<256;l++){
            unsigned char pixel[3]={(unsigned char)l,(unsigned char)l,(unsigned char)l};
            paint_pixel(pixel,c);
            for(int k=0;k<3;k++){assert(pixel[k]>=previous[k]);previous[k]=pixel[k];}
        }
    }
    unsigned char white[3]={60,60,60},silver[3]={60,60,60},black[3]={60,60,60};
    paint_pixel(white,1);paint_pixel(silver,5);paint_pixel(black,4);
    assert(white[0]>=175 && white[0]>silver[0]+75 && silver[0]>black[0]);
    if(argc==2&&!strcmp(argv[1],"--tone-test")){puts("NATIVE_PAINT_TONE_TESTS_OK");return 0;}
    if(argc==4&&!strcmp(argv[1],"mask")){
        if(!init(dlsym)||!load_paint_mask(argv[2]))return 1;
        FILE *f=fopen(argv[3],"wb");if(!f)return 1;fputs("P5\n495 570\n255\n",f);
        for(int y=0;y<570;y++)for(int x=0;x<495;x++)fputc(paint_mask(x-58,y-245)?255:0,f);
        return fclose(f)!=0;
    }
    if(argc!=4||!init(dlsym))return 2;
    int color=atoi(argv[3]);
    return color>=0&&color<10&&color_render(argv[1],argv[2],(unsigned)color)?0:1;
}
