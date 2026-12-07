/* A second click cancels an outstanding browser audio-unlock request. */
(function(root){
'use strict';
class PlaybackControl{
 constructor(actions){this.actions=actions;this.pending=false;this.generation=0;}
 cancel(){this.generation++;this.pending=false;this.actions.onChange();}
 async toggle(){
  if(this.pending||this.actions.isPlaying()){
   this.cancel();this.actions.pause();this.actions.onChange();return;
  }
  const generation=++this.generation;this.pending=true;this.actions.onChange();
  try{
   await this.actions.prepare();
   if(generation!==this.generation)return;
   this.actions.start();
  }catch(error){if(generation===this.generation)this.actions.onError(error);}
  finally{if(generation===this.generation){this.pending=false;this.actions.onChange();}}
 }
}
if(typeof module!=='undefined')module.exports={PlaybackControl};
else root.LG.PlaybackControl=PlaybackControl;
})(typeof window!=='undefined'?window:globalThis);
