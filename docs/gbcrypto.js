// compatible con `openssl enc -aes-256-cbc -pbkdf2 -a -A` (lo que usan ask.py y brain_poll.py)
const GB=(()=>{
  const te=new TextEncoder(), td=new TextDecoder(), C=globalThis.crypto;
  const b64=u=>btoa(String.fromCharCode(...u)), unb64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
  async function kiv(pass,salt){
    const base=await C.subtle.importKey('raw',te.encode(pass),'PBKDF2',false,['deriveBits']);
    const bits=new Uint8Array(await C.subtle.deriveBits({name:'PBKDF2',hash:'SHA-256',salt,iterations:10000},base,384));
    return {key:bits.slice(0,32),iv:bits.slice(32,48)};
  }
  async function enc(text,pass){
    const salt=C.getRandomValues(new Uint8Array(8)), {key,iv}=await kiv(pass,salt);
    const k=await C.subtle.importKey('raw',key,'AES-CBC',false,['encrypt']);
    const ct=new Uint8Array(await C.subtle.encrypt({name:'AES-CBC',iv},k,te.encode(text)));
    const out=new Uint8Array(16+ct.length); out.set(te.encode('Salted__')); out.set(salt,8); out.set(ct,16); return b64(out);
  }
  async function dec(s,pass){
    const raw=unb64(s), salt=raw.slice(8,16), {key,iv}=await kiv(pass,salt);
    const k=await C.subtle.importKey('raw',key,'AES-CBC',false,['decrypt']);
    return td.decode(await C.subtle.decrypt({name:'AES-CBC',iv},k,raw.slice(16)));
  }
  return {enc,dec};
})();
if(typeof module!=='undefined') module.exports=GB;
