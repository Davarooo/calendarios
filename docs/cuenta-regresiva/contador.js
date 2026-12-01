(function(){
var nodos=document.querySelectorAll('.calendariohoy-contador:not([data-listo])'),cache={};
function cargar(u){if(!cache[u])cache[u]=fetch(u).then(function(r){return r.json()});return cache[u]}
nodos.forEach(function(el){
 el.setAttribute('data-listo','1');
 cargar(el.getAttribute('data-datos')).then(function(D){
  var e=D.eventos[el.getAttribute('data-id')];if(!e)return;
  var p=e.fecha.split('-'),obj=new Date(+p[0],+p[1]-1,+p[2]),a=new Date(),hoy=new Date(a.getFullYear(),a.getMonth(),a.getDate());
  var n=Math.round((obj-hoy)/864e5),t=n<=0?D.i18n.hoy:n===1?D.i18n.uno:[D.i18n.varios[0],String(n),D.i18n.varios[2]];
  var link=el.querySelector('a');var caja=document.createElement('div');
  caja.setAttribute('style','font-family:system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif;background:'+e.fondo+';color:'+e.texto+';border-radius:14px;padding:16px 18px;max-width:420px;line-height:1.3');
  var num=document.createElement('div');num.setAttribute('style','font-size:40px;font-weight:800;letter-spacing:-.01em');
  if(t[0])num.appendChild(document.createTextNode(t[0]+' '));var b=document.createElement('span');b.style.color=e.acento;b.textContent=t[1];num.appendChild(b);if(t[2])num.appendChild(document.createTextNode(' '+t[2]));
  var txt=document.createElement('div');txt.setAttribute('style','font-size:16px;margin-top:4px');txt.textContent=e.frase;
  caja.appendChild(num);caja.appendChild(txt);
  if(link){link.setAttribute('style','display:inline-block;margin-top:8px;font-size:13px;color:'+e.texto);caja.appendChild(link)}
  el.innerHTML='';el.appendChild(caja);
 }).catch(function(){});
});
})();
