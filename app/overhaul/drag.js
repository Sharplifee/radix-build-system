/*rxdrag*/
(function(){
  function phone(){return innerWidth<=767}
  function paintMoves(){
    document.querySelectorAll('.rx-card[data-id]').forEach(card=>{
      if(card.querySelector('[data-movem]'))return;
      const mv=document.createElement('span');
      mv.className='rx-move';
      mv.dataset.movem=card.dataset.id;
      mv.textContent='Move';
      card.appendChild(mv);
    });
  }
  function lockScroll(on){
    document.documentElement.classList.toggle('rx-dragging',!!on);
    const sc=document.getElementById('sc');
    if(sc)sc.classList.toggle('rx-dragging',!!on);
    const board=document.querySelector('.rx-board');
    if(board)board.classList.toggle('rx-dragging',!!on);
  }
  const _render=render;
  render=function(){
    _render.apply(this,arguments);
    try{paintMoves()}catch(_){}
  };
  const obs=new MutationObserver(()=>lockScroll(document.body.classList.contains('dragging')));
  obs.observe(document.body,{attributes:true,attributeFilter:['class']});
  document.addEventListener('touchmove',e=>{
    if(document.body.classList.contains('dragging'))e.preventDefault();
  },{passive:false});
  try{paintMoves()}catch(_){}
  if(phone())try{paintMoves()}catch(_){}
})();
