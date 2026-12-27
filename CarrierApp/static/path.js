const one=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)]
one('#filter')?.addEventListener('input',e=>{
 const list=all('.career')
 list.forEach(c=>c.hidden=!c.textContent.toLowerCase().includes(e.target.value.trim().toLowerCase()))
 one('#none').hidden=list.some(c=>!c.hidden)
})
async function load(url,el,format){
 el.textContent='Loading…'
 try{const res=await fetch(url);if(!res.ok) throw Error();el.textContent=format(await res.json())}
 catch{el.textContent='Unable to load this right now. Please try again.'}
}
all('[data-road]').forEach(b=>b.onclick=()=>{
 one('dialog').showModal()
 load(b.dataset.road,one('#road'),data=>data.content.replace(/[*#]/g,''))
})
one('[data-match]')?.addEventListener('click',()=>load('/student/explore-career-ajax/',one('#match'),d=>{
 if(!d.success) return d.message
 const lines=[d.course_name+' · '+d.match_percent+'% match',d.insight]
 if(d.warning) lines.push('Check the course entry requirements against your stream and marks.')
 if(!d.colleges.length) lines.push('No colleges are currently listed for this course.')
 for(const c of d.colleges) lines.push([c.name,c.district,c.type].filter(Boolean).join(' · '))
 return lines.join('\n')
}))
const steps=all('fieldset')
if(steps.length){
 let i=Math.max(0,steps.findIndex(s=>!s.querySelector('input:checked')))
 function show(){
 steps.forEach((s,n)=>s.hidden=i!==n)
 one('#prev').disabled=i===0
 one('#next').hidden=i===steps.length-1
 one('#finish').hidden=!one('#next').hidden
 one('#count').textContent='Question '+(i+1)+' of '+steps.length
 one('progress').value=i+1
 }
 one('#prev').onclick=()=>{i--;show()}
 one('#next').onclick=()=>{if(steps[i].querySelector('input').reportValidity()){i++;show();steps[i].querySelector('input').focus()}}
 show()
}