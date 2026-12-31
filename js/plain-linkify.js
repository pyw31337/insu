// 평문 링크화: 정확 1건 상세, 동명 검색, 모호 평문(SDK 규칙)
(function(){
 var SDK='https://pyw31337.github.io/lets/sdk/lets-entity.js?v=20261230';
 var RULES=[['[data-insurer],.insurer-name,.company-name','insu_insurer'],['[data-product],.product-name','insu_product']];
 var NAMES={insu_insurer:['NH농협손해보험','NH농협생명','KB손해보험','DB손해보험','한화손해보험','롯데손해보험','하나손해보험','캐롯손해보험','악사손해보험','미래에셋생명','푸본현대생명','IBK연금보험','신한라이프','KB라이프','메트라이프','처브라이프','라이나생명','ABL생명','AIA생명','IM라이프','KDB생명','삼성생명','한화생명','교보생명','동양생명','흥국생명','DB생명','하나생명','삼성화재','현대해상','메리츠화재','흥국화재','MG손해보험']};
 function mark(){
 if(!document.body)return;
  RULES.forEach(function(r){document.querySelectorAll(r[0]).forEach(function(el){if(el.dataset.letsEntity||el.closest('a'))return;var n=(el.getAttribute('data-insurer')||el.getAttribute('data-product')||el.textContent||'').trim();if(n&&n.length<=80){el.dataset.letsEntity=r[1];el.dataset.name=n;}});});
  Object.keys(NAMES).forEach(function(kind){NAMES[kind].forEach(function(name){var walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);var nodes=[];while(walker.nextNode()){var node=walker.currentNode;if(node.nodeValue&&node.nodeValue.indexOf(name)>=0&&node.parentElement&&!node.parentElement.closest('a,button,script,style,[data-lets-entity]'))nodes.push(node);}nodes.slice(0,30).forEach(function(node){var i=node.nodeValue.indexOf(name);var span=document.createElement('span');span.dataset.letsEntity=kind;span.dataset.name=name;span.textContent=name;var after=node.splitText(i);after.nodeValue=after.nodeValue.slice(name.length);node.parentNode.insertBefore(span,after);});});});
  if(window.LetsEntity&&typeof window.LetsEntity.enhance==='function')window.LetsEntity.enhance(document);
 }
 function load(){if(window.LetsEntity){mark();return;}var s=document.createElement('script');s.src=SDK;s.defer=true;s.onload=mark;document.head.appendChild(s);}
 var mo=new MutationObserver(function(){mark();});
 function start(){load();mark();mo.observe(document.body,{childList:true,subtree:true});setTimeout(function(){mo.disconnect();},15000);}
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
