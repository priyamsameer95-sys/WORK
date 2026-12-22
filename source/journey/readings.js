// The dates refer to the measurements. Saved and current requests use identical transforms.
function satelliteTable(id,payload){
  const bad={notice:'This example has an unexpected structure. Inspect the provider JSON for details.'};
  if(id==='sat-ornl'){
    if(!Array.isArray(payload?.subset))return bad;
    const grouped=new Map();
    for(const value of payload.subset){
      if(!value?.calendar_date||!Array.isArray(value.data))continue;
      const date=value.calendar_date;
      if(!grouped.has(date))grouped.set(date,{date});
      if(['250m_16_days_NDVI','250m_16_days_pixel_reliability','ET_500m','ET_QC_500m'].includes(value.band))
        grouped.get(date)[value.band]=value.data[0];
    }
    const days=[...grouped.values()].sort((a,b)=>a.date.localeCompare(b.date));
    if(days.some(d=>'ET_500m' in d)){
      return {rows:days.map(d=>({date:d.date,raw:d.ET_500m,loss:Number.isFinite(d.ET_500m)&&d.ET_500m>=-32767&&d.ET_500m<=32700?(d.ET_500m/10).toFixed(1):null,quality:d.ET_QC_500m})),
        cols:[['Start date','date'],['Raw ET','raw'],['Water loss (mm)','loss'],['Quality flag','quality']],
        hint:'Each estimate covers eight days in one 500 m pixel. Water loss includes evaporation and plant transpiration.'};
    }
    if(days.length&&!days.some(d=>'250m_16_days_NDVI' in d))return bad;
    return {rows:days.map(d=>{
        const raw=d['250m_16_days_NDVI'],flag=d['250m_16_days_pixel_reliability'];
        const quality=({0:'Good',1:'Marginal',2:'Snow or ice',3:'Cloudy'})[flag]||'Unknown';
        const pass=flag===0&&Number.isFinite(raw)&&raw>=-2000&&raw<=10000;
        return {date:d.date,raw,quality,ndvi:pass?(raw/10000).toFixed(4):null};
      }),
      cols:[['Start date','date'],['Raw NDVI','raw'],['Pixel quality','quality'],['Filtered NDVI','ndvi']],
      hint:'NDVI measures greenness. This view divides valid readings by 10,000 and shows a dash when quality falls below “Good”. Each date starts a 16-day period.'};
  }
  if(!['sat-earth-search','api-0136','sat-dea-water','api-0348'].includes(id))return null;
  if(!Array.isArray(payload?.features))return bad;
  const features=payload.features;
  if(id==='sat-dea-water')return {rows:features.map(f=>{
    const p=f?.properties||{};
    return {id:p.uid,date:p.dt_wetobs?.slice?.(0,10),wet:typeof p.wet_sa_m2==='number'?count(p.wet_sa_m2):null,area:typeof p.area_m2==='number'?count(p.area_m2):null};
  }),cols:[['Waterbody','id'],['Observed','date'],['Wet area (m²)','wet'],['Footprint (m²)','area']],
    hint:'The timeseries link in JSON points to the observation history.'};
  if(id==='api-0348'){
    const rows=features.flatMap(f=>Array.isArray(f?.properties?.data)?f.properties.data:[]).map(d=>({date:d.time?.slice?.(0,4),...d.bands}));
    if(features.length&&!rows.length)return bad;
    return {rows,cols:[['Year','date'],['Green (%)','pv_pc_50'],['Dry (%)','npv_pc_50'],['Bare ground (%)','bs_pc_50']],
      hint:'Each percentage is the annual median for that cover type. The three values can add up to more or less than 100%.'};
  }
  const rows=features.map(f=>{
    const p=f?.properties||{},cloud=p['eo:cloud_cover'];
    return {platform:p.platform,date:String(p.datetime||p.start_datetime||'').slice(0,10),cloud:Number.isFinite(cloud)?cloud.toFixed(1)+'%':null,assets:Object.keys(f?.assets||{}).length};
  });
  return {rows,cols:[['Spacecraft','platform'],['Acquired','date'],...(rows.some(r=>r.cloud)?[['Cloud cover','cloud']]:[]),['Assets','assets']],
     hint:'Each row is a scene. Open JSON for the asset links. The scene list contains no pixel measurements.'};
}

// Preserve full text and Unicode code points without depending on hover.
function tableValue(value,limit=320){
  const text=String(value);
  if(text.length<=limit)return esc(text);
  let preview='',n=0;
  for(const ch of text){
    if(n++===limit)break;
    preview+=ch;
  }
  if(preview===text)return esc(text);
  return '<details class="longValue"><summary>'+esc(preview)+'… <span>Full value</span></summary>'+
    code(text,'Copy value')+'</details>';
}

// Read a small rectangular preview. Leave non-tabular and irregular files
// available in their original form. Never interpret an exported cell as HTML.
function csvPreview(data){
  const source=data.replace(/^\uFEFF/,'');
  const header=source.split(/\r?\n/,1)[0];
  const delimiter=['\t',';',','].sort((a,b)=>header.split(b).length-header.split(a).length)[0];
  if(!header.includes(delimiter))return {};
  const sample=[];
  let quoted=false,cell='',row=[],n=0;
  for(let i=0;i<=source.length;i++){
    const ch=source[i];
    if(quoted){
      if(ch==='"'&&source[i+1]==='"'){cell+='"';i++}
      else if(ch==='"')quoted=false;
      else cell+=ch;
    }else if(ch==='"'&&!cell)quoted=true;
    else if(ch===delimiter||ch==='\n'||ch==='\r'||ch===undefined){
      if(ch==='\r'&&source[i+1]==='\n')i++;
      if(!row.length&&!cell&&ch!==delimiter)continue;
      row.push(cell);cell='';
      if(row.length>256)return {};
      if(ch!==delimiter){
        if(n&&row.length!==sample[0].length)return {};
        if(n++<11)sample.push(row);
        row=[];
      }
    }else cell+=ch;
  }
  if(quoted||!sample.length)return {};
  const names=sample.shift().slice(0,5);
  const table='<div class="liveGrid"><table><thead><tr>'+names.map(v=>'<th scope="col">'+tableValue(v,90)+'</th>').join('')+
    '</tr></thead><tbody>'+sample.map(r=>'<tr>'+names.map((k,i)=>'<td data-label="'+esc(k)+'">'+tableValue(r[i])+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
  return {n:n-1,html:table+'<p class="readingNote">Preview of the first '+sample.length+' rows and '+names.length+' fields. Open CSV for the full response.</p>'};
}
