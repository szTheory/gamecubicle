#include "game_gx_replay.h"
#include "gamecubicle/gamecubicle.h"

#include <string.h>

enum { H=8, EVENTS=14, EVENT=16, META=44, MAIL=40, PIXELS=768, ROW=META+MAIL+PIXELS,
       AUDIO_META=84, AUDIO_BYTES=84+4*1680+84+4*144,
       TAPE=H+EVENTS*EVENT, EXPECT=8+EVENTS*EVENT+4*ROW+AUDIO_BYTES,
       OBSERVE=8+4*ROW+AUDIO_BYTES, SEGMENTS=2 };
enum {
    BAD_DOL = GX_REPLAY_BAD_DOL,
    BAD_REPLAY = GX_REPLAY_BAD_EXPECTATION,
    HOST = GX_REPLAY_HOST_STATE,
    GUEST = GX_REPLAY_GUEST_STOP,
    MISMATCH = GX_REPLAY_MISMATCH
};
_Static_assert(EXPECT==11104 && OBSERVE==10880 && TAPE==232 && AUDIO_BYTES==7464, "GX v2 bounds");

static uint32_t u32(const uint8_t*p){return (uint32_t)p[0]<<24|(uint32_t)p[1]<<16|(uint32_t)p[2]<<8|p[3];}
static uint64_t u64(const uint8_t*p){return (uint64_t)u32(p)<<32|u32(p+4);}
static void w32(uint8_t*p,uint32_t v){for(unsigned i=0;i<4;i++)p[i]=(uint8_t)(v>>(24-8*i));}
static void w64(uint8_t*p,uint64_t v){w32(p,(uint32_t)(v>>32));w32(p+4,(uint32_t)v);}
static gx_replay_status fail(gx_replay_result*r,gx_replay_status s,const char*n){r->reason=n;return s;}
static gx_replay_status drive(gc_machine*m,uint64_t target,gx_replay_result*r){
 gc_guest_time t={.struct_size=sizeof(t)}; if(gc_read_guest_time(m,&t)!=GC_OK||t.ticks_per_retired!=3||t.ticks>target||(target-t.ticks)%3)return fail(r,HOST,"clock");
 uint64_t left=(target-t.ticks)/3; if(left>UINT64_C(6162156)-r->retired)return fail(r,HOST,"budget");
 while(left){uint32_t n=left>GC_MAX_BUDGET?GC_MAX_BUDGET:(uint32_t)left;gc_progress p={0};
  if(gc_advance(m,n,&p)!=GC_OK)return fail(r,HOST,"advance");
  if(p.stop!=GC_BUDGET_EXHAUSTED)return fail(r,GUEST,p.stop==GC_UNSUPPORTED?"unsupported_guest":p.stop==GC_CLOCK_EXHAUSTED?"clock_exhausted":"guest_stop");
  if(!p.retired)return fail(r,GUEST,"no_progress");if(p.retired!=n)return fail(r,HOST,"advance_work");r->retired+=p.retired;left-=p.retired;}
 if(gc_read_guest_time(m,&t)!=GC_OK||t.ticks!=target)return fail(r,HOST,"tick");return GX_REPLAY_OK;
}
static gx_replay_status video(gc_machine*m,uint8_t*out,const uint8_t*exp,gx_replay_result*r){
 gc_video_info v={.struct_size=sizeof(v)};if(gc_read_video(m,&v,out+META+MAIL,PIXELS)!=GC_OK)return fail(r,HOST,"video_read");
 uint32_t q[]={v.flags,v.format,v.width,v.height,v.stride_bytes,v.required_bytes,v.parity};for(unsigned i=0;i<7;i++)w32(out+4*i,q[i]);w64(out+28,v.field_serial);w64(out+36,v.latch_tick);
 if(memcmp(out,exp,META))return fail(r,MISMATCH,"metadata");
 if(gc_read_memory(m,UINT32_C(0x80011500),out+META,MAIL)!=GC_OK)return fail(r,HOST,"mailbox_read");
 if(memcmp(out+META,exp+META,MAIL))return fail(r,MISMATCH,"mailbox");if(memcmp(out+META+MAIL,exp+META+MAIL,PIXELS))return fail(r,MISMATCH,"pixels");return GX_REPLAY_OK;
}
static void audio_meta(uint8_t*p,const gc_audio_read_info*i,const gc_audio_info*q){
 uint32_t a[]={q->capacity_frames,i->frames_read,i->source_kind,i->rate_numerator,i->ticks_per_frame};for(unsigned n=0;n<5;n++)w32(p+4*n,a[n]);
 uint64_t b[]={q->generation,q->oldest_serial,q->end_serial,q->refused_blocks,i->first_frame_serial,i->first_frame_tick,i->next_serial,i->lost_frames};for(unsigned n=0;n<8;n++)w64(p+20+8*n,b[n]);
}
static gx_replay_status audio(gc_machine*m,uint8_t*out,const uint8_t*exp,gx_replay_result*r){
 const uint32_t frames[2]={1680,144};uint64_t serial=0;
 for(unsigned s=0;s<SEGMENTS;s++){gc_audio_info q={.struct_size=sizeof(q)};gc_audio_read_info i={.struct_size=sizeof(i)};int16_t samples[2*1680];
  if(gc_query_audio(m,&q)!=GC_OK)return fail(r,HOST,"audio_query");gc_audio_cursor c={q.generation,serial};size_t count=frames[s];
  if(gc_read_audio(m,c,&i,samples,count)!=GC_OK)return fail(r,HOST,"audio_read");uint8_t meta[AUDIO_META];audio_meta(meta,&i,&q);if(memcmp(meta,exp,AUDIO_META))return fail(r,MISMATCH,s?"audio_terminal_metadata":"audio_complete_metadata");
  if(i.frames_read!=count||i.next_serial!=serial+count||i.lost_frames)return fail(r,MISMATCH,s?"audio_terminal_metadata":"audio_complete_metadata");
  memcpy(out,meta,AUDIO_META);for(size_t j=0;j<count*2;j++){uint16_t v=(uint16_t)samples[j];out[AUDIO_META+j*2]=(uint8_t)(v>>8);out[AUDIO_META+j*2+1]=(uint8_t)v;}
  if(memcmp(out,exp,AUDIO_META+count*4))return fail(r,MISMATCH,s?"audio_terminal_sample":"audio_complete_sample");out+=AUDIO_META+count*4;exp+=AUDIO_META+count*4;serial+=count;
 }
 return GX_REPLAY_OK;
}
gx_replay_status game_gx_replay(const uint8_t*dol,size_t ds,const uint8_t*ex,size_t es,uint8_t*ob,size_t cap,gx_replay_result*r){
 if(!r)return GX_REPLAY_HOST_STATE;*r=(gx_replay_result){.reason="none",.checkpoint="boot"};if(!ob||cap<OBSERVE)return fail(r,HOST,"output_buffer");
 if(!dol||ds!=4520||u32(dol+0xe0)!=UINT32_C(0x80003100))return fail(r,BAD_DOL,"dol_content");if(!ex||es!=EXPECT||memcmp(ex,"GCGXEX02",8))return fail(r,BAD_REPLAY,"replay_content");
 const uint64_t ticks[4]={UINT64_C(8108100),UINT64_C(11073348),UINT64_C(17003844),UINT64_C(18486468)};
 for(unsigned n=0;n<EVENTS;n++){const uint8_t*p=ex+H+n*EVENT;if(u64(p)!=UINT64_C(8138100)+(uint64_t)n*741312||(u32(p+8)&~GC_PAD_A)||p[13]||p[14]!=GC_PAD_STANDARD||p[15])return fail(r,BAD_REPLAY,"replay_event");}
 size_t rows=TAPE;for(unsigned n=0;n<4;n++){const uint8_t*p=ex+rows+n*ROW;if(u64(p+36)!=ticks[n]||u32(p+20)!=PIXELS)return fail(r,BAD_REPLAY,"replay_row");}
 const gc_create_options o={.struct_size=sizeof(o),.profile=GC_PROFILE_HOMEBREW_GX_AUDIO,.format=GC_CONTENT_DOL};gc_machine*m=NULL;gc_status cs=gc_create_homebrew_ex(&o,dol,ds,&m);
 if(cs==GC_MALFORMED_CONTENT)return fail(r,BAD_DOL,"dol_content");if(cs==GC_UNSUPPORTED_CONTENT)return fail(r,GUEST,"unsupported_content");if(cs!=GC_OK)return fail(r,HOST,"create");
 uint8_t temp[OBSERVE];memcpy(temp,"GCGXOB02",8);gx_replay_status st=drive(m,ticks[0],r);size_t rowout=8,rowexp=TAPE;
 r->checkpoint="boot";if(st==GX_REPLAY_OK)st=video(m,temp+rowout,ex+rowexp,r);rowout+=ROW;rowexp+=ROW;
 for(unsigned event=0;st==GX_REPLAY_OK&&event<EVENTS;event++){
  const uint8_t*p=ex+H+event*EVENT;st=drive(m,u64(p),r);if(st!=GX_REPLAY_OK)break;
  gc_pad_port pad={.struct_size=sizeof(pad),.device=GC_PAD_STANDARD,.buttons=u32(p+8),.stick_x=(int8_t)((int)p[12]-128)};
  if(gc_set_pad_port(m,p[14]-GC_PAD_STANDARD,&pad)!=GC_OK){st=fail(r,HOST,"pad_event");break;}
  if(event==3||event==11||event==13){unsigned checkpoint=event==3?1:event==11?2:3;
   st=drive(m,ticks[checkpoint],r);r->checkpoint=checkpoint==1?"return_one":checkpoint==2?"complete":"complete_settled";
   if(st==GX_REPLAY_OK)st=video(m,temp+rowout,ex+rowexp,r);rowout+=ROW;rowexp+=ROW;
  }
 }
 if(st==GX_REPLAY_OK)st=audio(m,temp+rowout,ex+rowexp,r);if(st==GX_REPLAY_OK)memcpy(ob,temp,sizeof(temp));gc_destroy(m);return st;
}
