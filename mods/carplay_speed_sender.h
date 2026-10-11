/* Native sender core. Not yet wired into the vendor app.
 * Owner MUST serialize all calls on the live iAP session's own event thread.
 * No worker calls, socket discovery, fake positions, or capability patching.
 * PASCD layout is a public reverse-engineering candidate, not Apple certification.
 */
#ifndef ID6_CARPLAY_SPEED_SENDER_H
#define ID6_CARPLAY_SPEED_SENDER_H
#include <stdint.h>
#include <stddef.h>

#define ID6_SPEED_SAMPLES 16
#define ID6_SPEED_PACKET 512
enum id6_speed_result {
    ID6_SPEED_ATTEMPTED = 0, ID6_SPEED_DISCONNECTED, ID6_SPEED_UNVERIFIED,
    ID6_SPEED_NOT_REQUESTED, ID6_SPEED_NO_SAMPLE, ID6_SPEED_STALE,
    ID6_SPEED_RATE_LIMIT, ID6_SPEED_INVALID, ID6_SPEED_OVERFLOW,
    ID6_SPEED_TRANSPORT_FAILED, ID6_SPEED_NOT_SPEED_FRAME
};
enum id6_speed_proof {
    ID6_PROOF_WIFI_OWNER = 1, ID6_PROOF_UNITS = 2, ID6_PROOF_GEAR = 4,
    ID6_PROOF_WIRE_FORMAT = 8, ID6_PROOF_SPEED_ADVERTISED = 16,
    ID6_PROOF_ALL = 31
};
/* Exact callback argument shape established from pinned libiap control sender.
 * Return value is raw: a nonnegative return does NOT prove phone receipt.
 * Transport must consume/copy packet before returning (stack-backed bytes).
 */
typedef int (*id6_speed_transport)(const unsigned char *, unsigned,
                                  unsigned, void *, unsigned);
struct id6_speed_sample { uint32_t ms, milli_mps; };
struct id6_speed_sender {
    uint32_t generation, proofs, last_ms, attempt_ms;
    unsigned connected, requested, count, have_last, have_attempt;
    unsigned session_byte, flag;
    char gear;
    struct id6_speed_sample samples[ID6_SPEED_SAMPLES];
    id6_speed_transport transport;
    void *userdata;
};
void id6_speed_init(struct id6_speed_sender *);
void id6_speed_connect(struct id6_speed_sender *, id6_speed_transport, void *,
                       unsigned session_byte, unsigned flag, uint32_t proofs);
void id6_speed_disconnect(struct id6_speed_sender *);
/* Full checksum/length-validated iAP control packet, same session only.
 * Invalid/unsupported START clears authorization; STOP clears buffered data.
 */
int id6_speed_request(struct id6_speed_sender *, const unsigned char *, size_t);
int id6_speed_sample(struct id6_speed_sender *, uint32_t generation,
                     uint32_t ms, unsigned raw_kmh, char gear);
int id6_speed_packet(const struct id6_speed_sample *, unsigned count, char gear,
                     unsigned char *, size_t, size_t *);
int id6_speed_tick(struct id6_speed_sender *, uint32_t now_ms, int *raw_return);
/* Vendor's exported SendiAPRawDataToHS(handle, control bytes, byte count).
 * In-process, same owner thread only; no offsets/pointers guessed by this core.
 */
typedef int (*id6_vendor_raw_send)(void *, const unsigned char *, unsigned);
struct id6_vendor_speed {
    struct id6_speed_sender sender;
    id6_vendor_raw_send send_raw;
    void *handle;
};
void id6_vendor_speed_init(struct id6_vendor_speed *);
int id6_vendor_speed_bind(struct id6_vendor_speed *, id6_vendor_raw_send,
                          void *handle, unsigned session_byte, uint32_t proofs);
void id6_vendor_speed_unbind(struct id6_vendor_speed *);
/* CarPlay owner lifecycle adapter. Not installed into the binary yet.
 * thread_id MUST be read from pthread_self by the caller, never guessed.
 * Samples/request/tick/close all run on the registered owner event thread.
 * ready only after successful Create+Start and validated live session.
 * Uses SendiAPMessage(CarPlay object, bytes, count), whose original constructor
 * copies the packet before enqueue. Do not pass the bootstrap iAP handle here.
 */
struct id6_carplay_owner {
    struct id6_vendor_speed vendor;
    uintptr_t thread_id;
    uint32_t requests, attempts, errors;
};
void id6_carplay_owner_init(struct id6_carplay_owner *);
int id6_carplay_owner_ready(struct id6_carplay_owner *, uintptr_t thread_id,
                            id6_vendor_raw_send send_message, void *carplay_object,
                            unsigned session_byte, uint32_t proofs);
int id6_carplay_owner_request(struct id6_carplay_owner *, uintptr_t thread_id,
                              const unsigned char *, size_t);
int id6_carplay_owner_sample(struct id6_carplay_owner *, uintptr_t thread_id,
                             uint32_t generation, uint32_t ms, unsigned kmh, char gear);
int id6_carplay_owner_tick(struct id6_carplay_owner *, uintptr_t thread_id,
                           uint32_t ms, int *raw_return);
int id6_carplay_owner_close(struct id6_carplay_owner *, uintptr_t thread_id);
/* Bridge the already checksum-validated MCU frame to the owner-thread sender.
 * Caller must marshal a copy from the GUI/MCU thread; never call across threads.
 * This is decoded channel5/D0/43/55, NOT arbitrary raw CAN or raw UART.
 * Actual PRND must be provided separately; reverse UI false is NOT D.
 */
struct id6_vehicle_observation {
    uint32_t generation, ms;
    unsigned channel, type;
    const unsigned char *payload;
    size_t length;
    char gear;
    unsigned gear_verified;
};
int id6_carplay_owner_vehicle(struct id6_carplay_owner *, uintptr_t thread_id,
                              const struct id6_vehicle_observation *);
/* Build an augmented 1D01 packet, never sends it. Requires verified source,
 * gear, wire format and runtime owner BEFORE advertisement. Existing identity
 * fields preserved; component22 must be absent (no replacing unknown GPS).
 * No overlapping buffers. On rejection output length is zero.
 */
int id6_speed_identification(const unsigned char *, size_t,
                              unsigned char *, size_t, size_t *, uint32_t proofs);
#endif
