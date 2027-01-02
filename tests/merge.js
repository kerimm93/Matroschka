() => {
 const check=(v,label)=>{if(!v)throw Error(label)};
 const d=(id,text='abc')=>({id,title:id,text,parentDocId:null,parentMark:null,siblingOrder:0,quote:'',branch:'',created:'t',updated:'t'});
 const m={id:'M',docId:'A',start:0,end:3,starter:true,action:false,chunk:false,orphan:false,dismissed:false,created:'t',quote:'abc'};
 const base=checkedContent({docs:[d('A'),d('B')],marks:[m],deleted:[]});
 function run(modify){
   const l=structuredClone(base),r=structuredClone(base);
   modify(l,r);
   return reconcile(base,l,r);
 }
 const mixed=run((l,r)=>{
   l.docs.push(d('C'));r.docs.push(d('D'));
   l.docs[0].text='before abc';r.docs[1].title='renamed';
   l.docs[0].links=[{label:'B',target:'B'}];
   r.marks[0].review.due=42;
 });
 check(mixed.result.docs.length===4&&mixed.result.docs[1].title==='renamed'&&mixed.result.docs[0].links[0].target==='B','add and wiki');
 check(mixed.result.marks[0].orphan&&mixed.result.marks[0].review.due===42,'inconsistent anchor');
 const move=run((l,r)=>{
   l.docs[0].text='abc\nnext';r.docs[0].text='prev\nabc';r.marks[0].start=5;r.marks[0].end=8;
   l.docs[1].parentDocId='A';l.docs[1].parentMark='M';l.docs[1].quote='abc';
   l.marks[0].reviewTransferred=true;
 });
 check(move.result.marks[0].start===5&&!move.result.marks[0].orphan&&move.result.docs[1].parentMark==='M','anchor and expand');
 check(run((l,r)=>{l.docs[0].text=r.docs[0].text='same'}).conflicts.length===0,'identical');
 check(run((l,r)=>{l.docs.pop();r.docs[1].text='edit'}).conflicts.length===1,'delete edit');
 check(run((l,r)=>{l.docs[1].parentDocId='A';r.docs[1].siblingOrder=5}).conflicts.length===1,'move reorder');
 const cycle=run((l,r)=>{l.docs[0].parentDocId='B';r.docs[1].parentDocId='A'});
 let blocked=false;try{checkedContent(cycle.result)}catch{blocked=true}
 check(blocked,'cycle');
 check(run((l,r)=>{Object.assign(l.marks[0],{action:true,starter:false,taskStatus:'done'});r.docs[1].focusAt=50}).result.marks[0].taskStatus==='done','action');
 const ranked=ids=>({docs:[...ids].map((id,i)=>({...d(id),siblingOrder:i})),marks:[],deleted:[]});
 const reorder=reconcile(ranked('ABC'),ranked('BAC'),ranked('ACB'));
 check(reorder.conflicts.length===1&&reorder.conflicts[0].key.startsWith('Geschwister'),'permutation');
 const tree=ranked('ABCD');
 tree.docs[2].parentDocId='A';tree.docs[3].parentDocId='C';
 const shifted=structuredClone(tree);shifted.docs[2].parentDocId='B';
 const edited=structuredClone(tree);edited.docs[3].text='kept';
 const subtree=reconcile(tree,shifted,edited).result;
 check(subtree.docs[2].parentDocId==='B'&&subtree.docs[3].parentDocId==='C'&&subtree.docs[3].text==='kept','subtree');
 const removed=run(l=>l.docs.pop()).result;
 check(removed.deleted.includes('docs:B')&&reconcile(base,base,removed).result.docs.length===1,'tombstone');
 check(mergeText('a\nb\nc','A\nb\nC','a\nB\nc',()=>{throw Error('false conflict')})==='A\nB\nC','multiple hunks');
}
