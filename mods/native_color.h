/* Runtime-only model-specific paint synthesis. Not an OEM configurable paint renderer.
 * Original decoded JPEG pixels outside reviewed body masks are left unchanged.
 * Two fixed lossless PNGs in /tmp; no palette-sized image bank or persistent image cache.
 */
#define NJ_USE_LIBC 0
#define NJ_CHROMA_FILTER 0
__attribute__((visibility("hidden"))) void *njAllocMem(int size){return size>0&&size<=4194304?p_malloc((size_t)size):0;}
__attribute__((visibility("hidden"))) void njFreeMem(void *p){p_free(p);}
__attribute__((visibility("hidden"))) void njFillMem(void *p,unsigned char b,int size){memset(p,b,(size_t)size);}
__attribute__((visibility("hidden"))) void njCopyMem(void *p,const void *s,int size){memcpy(p,s,(size_t)size);}
#include "vendor/nanojpeg.c"
static const unsigned char paints[10][3]={
    {125,125,125},{235,235,230},{225,221,210},{48,51,56},{32,33,35},
    {157,165,171},{85,88,92},{34,93,151},{145,30,35},{36,67,110}};
static unsigned char paint_bits[11482];
static int mask_ready;
static int load_paint_mask(const char *source){
    mask_ready=0;size_t n=length(source),slash=0;
    for(size_t i=0;i<n;i++)if(source[i]=='/')slash=i+1;
    if(!slash||slash>160||n-slash!=14||!prefix(source+slash,"tile-"))return 0;
    char path[200];for(size_t i=0;i<slash;i++)path[i]=source[i];path[slash]=0;
    char model[4]={source[slash+5],source[slash+6],source[slash+7],0};
    append(path,sizeof(path),path,"paint-");append(path,sizeof(path),path,model);append(path,sizeof(path),path,".mask");
    FILE *f=f_open(path,"rb");if(!f)return 0;
    unsigned char head[8],extra;const unsigned char expected[8]={'I','D','6','M',122,1,243,0};
    int ok=f_read(head,1,8,f)==8;
    for(int i=0;i<8&&ok;i++)if(head[i]!=expected[i])ok=0;
    if(ok)ok=f_read(paint_bits,1,sizeof(paint_bits),f)==sizeof(paint_bits)&&f_read(&extra,1,1,f)==0;
    f_close(f);mask_ready=ok;return ok;
}
static int paint_mask(int x,int y){
    if(!mask_ready||x<0||y<0||x>=378||y>=243)return 0;
    unsigned p=(unsigned)(y*378+x);return (paint_bits[p/8]>>(p%8))&1;
}
/* A bitmap has no physical normals/material data. These monotone transfer
 * curves approximate diffuse paint and neutral clearcoat, not calibrated paint.
 * White needs a broad bright midtone, rather than silver's deep metallic shade.
 * Keep dark seams dark and original texture through every curve segment. */
static int paint_curve(int light,const unsigned char *values){
    static const unsigned char knots[8]={0,18,35,60,100,160,230,255};
    for(int i=1;i<8;i++)if(light<=knots[i])
        return values[i-1]+(light-knots[i-1])*(values[i]-values[i-1])/(knots[i]-knots[i-1]);
    return values[7];
}
static void paint_pixel(unsigned char *rgb,unsigned color){
    int light=(77*rgb[0]+150*rgb[1]+29*rgb[2])>>8;
    static const unsigned char white[8]={0,24,100,175,215,238,251,255};
    static const unsigned char pearl[8]={0,22,92,166,209,235,250,255};
    static const unsigned char diffuse[8]={0,12,30,65,112,174,235,255};
    int base=paint_curve(light,color==1?white:color==2?pearl:diffuse);
    /* Metallic clearcoat is achromatic; solid Jet Black has less sparkle. */
    int gloss=light>100?(light-100)*(color==4?48:80)/155:0;
    if(color==1||color==2)gloss=0;
    for(int c=0;c<3;c++){
        int v=base*paints[color][c]/((color==1||color==2)?235:128);
        v+=gloss;
        if(color>2&&v>220)v=220+(v-220)/4;
        if(v>255)v=255;
        rgb[c]=(unsigned char)v;
    }
}
static void le32(unsigned char *p,unsigned v){for(unsigned i=0;i<4;i++)p[i]=(unsigned char)(v>>(8*i));}
static void be32(unsigned char *p,unsigned v){for(unsigned i=0;i<4;i++)p[i]=(unsigned char)(v>>(24-8*i));}
static unsigned color_crc(const unsigned char *p,unsigned n){
    unsigned c=0xffffffff;while(n--){c^=*p++;for(int i=0;i<8;i++)c=(c>>1)^(0xedb88320u&(0u-(c&1)));}return ~c;
}
static int color_render(const char *source,const char *output,unsigned color){
    if(color>9||!p_malloc||!p_free||(color&&!load_paint_mask(source)))return 0;
    FILE *f=f_open(source,"rb");if(!f)return 0;
    if(f_seek(f,0,SEEK_END)){f_close(f);return 0;}long size=f_tell(f);
    if(size<16||size>131072||f_seek(f,0,SEEK_SET)){f_close(f);return 0;}
    unsigned char *encoded=p_malloc((size_t)size);if(!encoded){f_close(f);return 0;}
    int read_ok=f_read(encoded,1,(size_t)size,f)==(size_t)size;f_close(f);
    njInit();int decoded=read_ok&&njDecode(encoded,(int)size)==NJ_OK;
    p_free(encoded);
    if(!decoded||njGetWidth()!=495||njGetHeight()!=570||!njIsColor()){njDone();return 0;}
    unsigned char *rgb=njGetImage();
    for(int y=0;y<243;y++)for(int x=0;x<378;x++)if(color&&paint_mask(x,y))
        paint_pixel(rgb+3*((y+245)*495+x+58),color);
    /* PNG with stored DEFLATE blocks: no libpng/zlib dependency and no recompression loss. */
    const unsigned raw_size=1486*570,blocks=(raw_size+65534)/65535,idat_size=raw_size+blocks*5+6,total=idat_size+57;
    unsigned char *raw=p_malloc(raw_size),*png=p_malloc(total);
    if(!raw||!png){p_free(raw);p_free(png);njDone();return 0;}
    for(unsigned y=0;y<570;y++){raw[y*1486]=0;memcpy(raw+y*1486+1,rgb+y*1485,1485);}
    const unsigned char signature[8]={137,80,78,71,13,10,26,10};memcpy(png,signature,8);
    be32(png+8,13);memcpy(png+12,"IHDR",4);be32(png+16,495);be32(png+20,570);
    png[24]=8;png[25]=2;png[26]=png[27]=png[28]=0;be32(png+29,color_crc(png+12,17));
    be32(png+33,idat_size);memcpy(png+37,"IDAT",4);unsigned at=41;
    png[at++]=0x78;png[at++]=0x01;
    unsigned used=0,a=1,b=0;
    while(used<raw_size){unsigned n=raw_size-used;if(n>65535)n=65535;
        png[at++]=(unsigned char)(used+n==raw_size);png[at++]=(unsigned char)n;png[at++]=(unsigned char)(n>>8);
        png[at++]=(unsigned char)~n;png[at++]=(unsigned char)(~n>>8);memcpy(png+at,raw+used,n);at+=n;used+=n;
    }
    for(unsigned i=0;i<raw_size;i++){a=(a+raw[i])%65521;b=(b+a)%65521;}
    be32(png+at,(b<<16)|a);at+=4;be32(png+at,color_crc(png+37,idat_size+4));at+=4;
    be32(png+at,0);memcpy(png+at+4,"IEND",4);be32(png+at+8,color_crc(png+at+4,4));at+=12;
    int ok=at==total&&write_file(output,png,total);p_free(raw);p_free(png);njDone();return ok;
}
#undef IN
