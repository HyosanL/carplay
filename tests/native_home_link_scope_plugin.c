/* Deliberately loaded RTLD_LOCAL, like a GUI plugin. No Bluetooth transport. */
#include <dlfcn.h>
static int link_type;
int _ZN2lk15get_lylink_typeEv(void){return link_type;}
void fixture_link_type(int value){link_type=value;}
typedef void *(*resolver_fixture)(void *,const char *);
resolver_fixture fixture_resolver(void){
    /* Match the ARM dispatcher's GUI-owned PLT address exactly in concept:
     * a PLT tail jump leaves the HELPER as dlsym's return-address caller.
     * A C wrapper calling dlsym from this plugin would use a different scope
     * and incorrectly make the old global lookup pass. Ubuntu fixture=x86_64. */
#if defined(__x86_64__)
    resolver_fixture r;__asm__("lea dlsym@PLT(%%rip), %0":"=r"(r));return r;
#else
#error This Linux loader fixture requires x86_64; target ARM is compiled separately
#endif
}
