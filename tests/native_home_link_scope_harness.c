/* Exercise actual glibc dlopen/dlsym scopes, not a stubbed link getter. */
#include <assert.h>
#include <dlfcn.h>
#include <string.h>
#include "../mods/native_id6.c"

struct scope_control {int id,show;};
static struct scope_control nodes[]={{30001,1},{800052,0},{94001,1}};
static int page,opened;
static char pictures[3][128];
static void *lookup(void *a,int id){assert(a==(void *)1);for(unsigned i=0;i<3;i++)if(nodes[i].id==id)return nodes+i;return 0;}
static int shown(void *p){return ((struct scope_control *)p)->show;}
static void show(void *p,int v){((struct scope_control *)p)->show=!!v;}
static int current(void *p){assert(p==nodes);return page;}
static void picture(void *p,const char *name){assert(p==nodes+1);assert(!name[0]);}
static void status_picture(void *p,int state,const char *name){assert(p==nodes+1&&state>=0&&state<3);snprintf(pictures[state],128,"%s",name);}
static void *context(void){return (void *)2;}
static void open_link(void *p,const char *name,void *intent){assert(p==(void *)2&&!intent&&!strcmp(name,"lylinkviewActivity"));opened++;}

int main(int argc,char **argv){
    assert(argc==2);
    void *owner=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL);assert(owner);
    resolver (*get_resolver)(void)=(void *)dlsym(owner,"fixture_resolver");
    void (*set_type)(int)=(void *)dlsym(owner,"fixture_link_type");assert(get_resolver&&set_type);
    resolver r=get_resolver();
    assert(!r(0,"_ZN2lk15get_lylink_typeEv")); /* old r49 gate ALWAYS hides it */
    id6_ui_init(r);assert(ui_link_type);
    find_control=lookup;is_visible=shown;visible=show;current_page=current;
    set_picture=picture;ui_button_pic=status_picture;ui_instance=context;open_activity=open_link;
    for(int type=0;type<=5;type++){
        set_type(type);assert(ui_link_type()==type);id6_ui_resume();page=0;blank=0;nodes[0].show=1;
        id6_ui_refresh((void *)1);int supported=type>=1&&type<=4;
        assert(nodes[1].show==supported);
        if(supported){
            assert(strstr(pictures[0],type<=2?"carplay-normal.png":"android-auto-normal.png"));
            assert(id6_ui_rotate(60,(void *)1)==6);assert(ui_jog_shortcut);
            assert(strstr(pictures[0],"-selected.png"));
            assert(id6_ui_open((void *)1));
            id6_ui_focus_cancel((void *)1);ui_jog_shortcut=0;id6_ui_refresh((void *)1);
            assert(strstr(pictures[0],"-normal.png"));
        }else assert(!id6_ui_open((void *)1));
        page=1;id6_ui_refresh((void *)1);assert(!nodes[1].show&&!id6_ui_open((void *)1));
        page=0;nodes[0].show=0;id6_ui_refresh((void *)1);assert(!nodes[1].show);
        nodes[0].show=1;blank=1;id6_ui_refresh((void *)1);assert(!nodes[1].show);blank=0;
    }
    assert(opened==4);
    /* No leak of the owner's symbol into the global namespace after fallback. */
    assert(!r(0,"_ZN2lk15get_lylink_typeEv"));
    assert(!id6_ui_owner_symbol(r,"id6_missing_symbol"));
    dlclose(owner);
    puts("NATIVE_HOME_LOCAL_SCOPE_CONNECTED_SHORTCUT_OK");return 0;
}
