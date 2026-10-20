/* r41 EXPERIMENT: planar yaw inferred from steering + speed, NOT a gyro.
 * These constants are hypotheses, not calibration of the installed CAN44.
 * No GNSS availability or absolute heading is inferred here.
 */
#ifndef ID6_CARPLAY_YAW_IPC_H
#define ID6_CARPLAY_YAW_IPC_H
#include <stdint.h>
#define ID6_YAW_IPC_PATH "/tmp/id6-vehicle-yaw.bin"
#define ID6_YAW_IPC_MAGIC 0x31575956u
#define ID6_YAW_STATUS_PATH "/tmp/id6-carplay-yaw.status"
#define ID6_YAW_STATUS_MAGIC 0x31574159u
#define ID6_YAW_FLAGS_ALL 7u
struct id6_yaw_snapshot {
    uint32_t magic,sequence,producer,ms,speed_ms,angle_ms;
    uint32_t kmh,word,gear,flags,reserved0,reserved1;
};
enum id6_yaw_result {
    ID6_YAW_SENT=0, ID6_YAW_NOT_REQUESTED, ID6_YAW_NO_SOURCE,
    ID6_YAW_BAD_SOURCE, ID6_YAW_STALE, ID6_YAW_SOURCE_SKEW,
    ID6_YAW_OLD_SESSION, ID6_YAW_UNKNOWN_GEAR, ID6_YAW_ENVELOPE,
    ID6_YAW_DUPLICATE, ID6_YAW_RATE_LIMIT, ID6_YAW_TRANSPORT_FAILED,
    ID6_YAW_DISABLED, ID6_YAW_OVERFLOW
};
#endif
