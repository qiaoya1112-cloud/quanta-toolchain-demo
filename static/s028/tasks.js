/* Pure task matching helpers, shared by task lists and detail views. */
window.S028Tasks = {
  match(task, home, props, library, packages) {
    if (!home || task.plan_type === '无指令') return [];
    const names = new Set(props.filter(p=>home.props.includes(p.id)).map(p=>p.name));
    const result = new Map();
    packages.filter(p=>['上线','启用'].includes(p.status)&&p.scene===home.scene).forEach(pack=>{
      (pack.keys||[]).forEach(key=>{
        const cut=key.lastIndexOf('-'),id=key.slice(0,cut),version=key.slice(cut+1);
        const item=library.find(i=>i.id===id&&i.status==='启用'&&i.scene===home.scene&&home.workspaces.includes(i.zone));
        const row=item?.versions.find(v=>v.version===version&&v.status==='启用');
        if(!row)return;
        const required=String(row.props||'').split(/[、,，]/).map(p=>p.trim()).filter(Boolean);
        if(!required.length||!required.every(p=>names.has(p)))return;
        if(!result.has(key))result.set(key,{key,id,name:item.name,version,workspace:item.zone,props:required,description:row.description||'',target_hours:Math.min(Number(row.target)||1,task.hour_limit),packages:[]});
        result.get(key).packages.push(pack.name);
      });
    });
    return [...result.values()];
  },
  hours(records) {return records.reduce((sum,r)=>sum+Number(r.duration||0),0)/3600;}
};
