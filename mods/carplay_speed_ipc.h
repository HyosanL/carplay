#ifndef ID6_SPEED_IPC_H
#define ID6_SPEED_IPC_H
#include <stdint.h>
#define ID6_SPEED_IPC_PATH "/tmp/id6-vehicle-speed.bin"
#define ID6_SPEED_IPC_MAGIC 0x31505356u
struct id6_speed_snapshot {uint32_t magic,sequence,ms,kmh,gear,valid,producer,reserved;};
static char id6_confirmed_gear(unsigned raw) {
    /* This device: user confirmed 34->32->33 as P->R->D. N remains unknown. */
    return raw==0x34?'P':raw==0x32?'R':raw==0x33?'D':0;
}
#endif
