// Saved Open-Meteo hours are local wall times. Do not shift them to the
// visitor's time zone, including when a forecast crosses midnight.
function flowChart(box,data){
  const hourly=data.hourly,rain=Array.isArray(hourly.precipitation);
  const field=rain?'precipitation':'temperature_2m',values=hourly[field],times=hourly.time;
  const last=values.length-1,unit=rain?' mm':data.hourly_units[field];
  const day=i=>shortDay(times[i].slice(0,10)),clock=i=>times[i].slice(11,16);
  const dates=day(0)===day(last)?day(0):day(0).split(' ')[0]+'–'+day(last);
  const row=flowNode('div','flRow',`<b>${rain?'Mumbai':'New Delhi'}</b><span>${esc(dates)} · IST</span>`);
  const metric=flowNode('div','flMetric','<strong></strong><span></span>');
  const low=rain?0:Math.min(...values),high=Math.max(...values);
  const x=i=>6+488*i/last;
  // A dry forecast stays on the baseline. A constant temperature sits midway.
  const y=v=>high===low?(rain?135:78):135-114*(v-low)/(high-low);
  const points=values.map((v,i)=>x(i)+','+y(v));
  const plot=flowNode('div','flPlot',`
    <svg viewBox="0 0 500 154" preserveAspectRatio="none" aria-hidden="true">
      <defs><pattern id="flShade" width="5" height="5" patternUnits="userSpaceOnUse"><path d="M0 5L5 0" stroke="#B9CEC7"/></pattern></defs>
      ${[21,78,135].map(h=>`<path d="M6 ${h}H494" stroke="#D8DDE3" stroke-dasharray="3 4" vector-effect="non-scaling-stroke"/>`).join('')}
      <path d="M${points.join(' L')} L494 135H6Z" fill="url(#flShade)"/>
      <polyline points="${points.join(' ')}" fill="none" stroke="#03543F" stroke-width="2.4" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>
      <line y1="5" y2="147" stroke="#0B0D10" vector-effect="non-scaling-stroke"/>
    </svg>
    <i aria-hidden="true"></i>
    <input type="range" min="0" max="${last}" step="1" value="${last===23?14:Math.floor(last/2)}"
      aria-label="${rain?'Mumbai precipitation':'New Delhi temperature'} by hour">`);
  const marker=plot.querySelector('line'),dot=plot.querySelector('i'),slider=plot.querySelector('input');
  function scrub(){
    const i=Number(slider.value),v=values[i],when=clock(i)+' · '+day(i).replace(/ \d{4}$/,'');
    marker.setAttribute('x1',x(i));
    marker.setAttribute('x2',x(i));
    dot.style.left=x(i)/5+'%';
    dot.style.top=y(v)/1.54+'%';
    metric.querySelector('strong').textContent=v+unit;
    metric.querySelector('span').textContent=when;
    slider.setAttribute('aria-valuetext',day(i)+' at '+clock(i)+' IST, '+v+unit);
  }
  slider.addEventListener('input',scrub);
  scrub();
  const axis=flowNode('div','flAxis');
  const ticks=last===23?[0,6,12,18,23]:times.map((_,i)=>i);
  for(const i of ticks){
    const tick=flowNode('span','',esc(clock(i)));
    tick.style.position='absolute';
    if(i===0)tick.style.left='0';
    else if(i===last)tick.style.right='0';
    else{
      tick.style.left=x(i)/5+'%';
      tick.style.transform='translateX(-50%)';
    }
    axis.append(tick);
  }
  box.append(row,metric,plot,axis);
}

function flowRate(box,data){
  const rate=data.rates.INR;
  const label=flowNode('div','flLabel','Reference rate · '+esc(shortDay(data.date)));
  const metric=flowNode('div','flMetric',`<strong>${esc(String(rate))} INR</strong><span>per US dollar</span>`);
  const amount=flowNode('label','flAmount','Amount in USD<input type="number" inputmode="decimal" min="0" max="1000000000" step="0.01" value="100" required>');
  const input=amount.querySelector('input'),output=flowNode('output','flConverted');
  output.setAttribute('aria-label','Converted amount in Indian rupees');
  const formatter=new Intl.NumberFormat('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2});
  function convert(){
    output.textContent=input.validity.valid?formatter.format(input.valueAsNumber*rate)+' INR':'Enter a valid USD amount.';
  }
  input.addEventListener('input',convert);
  convert();
  box.append(label,metric,amount,output);
}
