#define main unused_native_main
#include "native_id6_harness.c"
#undef main
static const char *app;
static int opens,active_slide,overlay_shown;
static int status_shown(void *ui){assert(ui==(void *)1);return overlay_shown;}
static const char *current_name(void *unused){(void)unused;return app;}
static void open_main(void *ui,const char *name,void *intent){assert(ui==(void *)1&&!strcmp(name,"mainActivity")&&!intent);opens++;}
static void *slides(void *act,int id){(void)act;return id>=30001&&id<=30004?(void *)(intptr_t)id:0;}
static int slide_visible(void *p){return (intptr_t)p==active_slide;}
int main(void){
    assert(init(lookup));ui_instance=instance;current_app_name=current_name;status_bar_shown=status_shown;open_activity=open_main;find_control=slides;is_visible=slide_visible;
    unsigned char p[32]={0};p[4]=0xd0;p[10]=0x4b;p[11]=0x81;p[13]=0x43;p[14]=0x31;uintptr_t a[]={2,(uintptr_t)p};
    const char *native[]={"btsettingActivity","btMusicActivity","musicActivity","videoActivity","eqActivity","bgActivity","carActivity","linkhelpActivity","linkDisplayAdjustActivity"};
    for(unsigned i=0;i<9;i++){
        app=native[i];tilt_held[2]=0;assert(left_home(a)==1&&opens==(int)i+1);
        assert(left_home(a)==1&&opens==(int)i+1);p[14]=0x30;assert(!left_home(a)&&!tilt_held[2]);p[14]=0x31;
    }
    const char *excluded[]={"settingsActivity","lylinkviewActivity","backcarwindowActivity","callingActivity","btOutgoingActivity","factoryActivity","KeyboardActivity","statusbar","unknownActivity"};
    for(unsigned i=0;i<9;i++){app=excluded[i];assert(!left_home(a)&&opens==9);}
    app="mainActivity";active_slide=30001;assert(!left_home(a));
    for(int id=30002;id<=30004;id++){active_slide=id;tilt_held[2]=0;assert(left_home(a)==id);assert(opens==9);}
    app="musicActivity";tilt_held[2]=0;blank=1;assert(!left_home(a));blank=0;
    overlay_shown=1;assert(!left_home(a)&&opens==9);overlay_shown=0;
    status_bar_shown=0;assert(!left_home(a)&&opens==9);status_bar_shown=status_shown;
    p[13]=0x44;assert(!left_home(a));p[13]=0x43;p[14]=0x32;assert(!left_home(a));p[14]=0x31;
    p[12]=1;assert(!left_home(a));p[12]=0;
    assert(opens==9);puts("NATIVE_LEFT_HOME_WHITELIST_HOLD_EXCLUSIONS_OK");return 0;
}
