/* The preview generator runs precisely the on-device C decoder/paint/PNG code. */
#include <stdlib.h>
#include <dlfcn.h>
#include <string.h>
#include "../mods/native_id6.c"
int main(int argc,char **argv){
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
