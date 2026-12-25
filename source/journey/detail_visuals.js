// Examples are local to the current record. Never infer live requests from a preview.
function flowIllustration(p,box,raw){
  const reading=flowNode('div','flReading');
  reading.setAttribute('aria-live','polite');
  reading.setAttribute('aria-atomic','true');
  const describe=(title,body)=>{
    reading.innerHTML='<strong>'+esc(title)+'</strong><p>'+esc(body)+'</p>';
  };
  const figure=flowNode('div','flFigure');
  if(p.visual==='sign'){
    const marks=[
      'M-8 7v-4L4-9l4 4L-4 7zM2-7l4 4',
      'M-10-7L11 0l-21 7 3-7zM-7 0H9',
      'M-9 0l6 6L9-7',
      'M0-7V0l5 3M-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0',
      'M-7-7L7 7M-7 7L7-7'
    ];
    flowChoices(box,p.stages.map(s=>s.label),i=>{
      const stage=p.stages[i];
      const signed=stage.excerpt.statusKey==='contract_status.signed';
      figure.innerHTML=`<svg class="flContract" viewBox="0 0 280 128" width="100%" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7">
        <path d="M88 6h80l22 22v94H88zM168 6v22h22"/>
        <path d="M102 29h42" stroke-width="5"/>
        <path d="M102 46h74m-74 10h61m-61 10h70m-70 10h51M102 105h54" opacity=".45"/>
        ${signed?'<path d="M104 101c20-34 6 11 15-4s-2 12 15 0l13 1" stroke-linecap="round"/>':''}
        <g transform="translate(189 96)"><circle r="19" fill="currentColor"/>
        <path d="${marks[i]}" stroke="white" stroke-linecap="round" stroke-linejoin="round" stroke-width="2.2"/></g>
      </svg>`;
      describe(stage.label,stage.meaning);
      flowJSON(raw,stage.excerpt,'Status field · JSON');
    });
    box.append(figure,reading);
  }else if(p.visual==='files'){
    const total=p.files.reduce((sum,f)=>sum+f.excerpt.size,0);
    const meter=flowNode('meter','');
    meter.min=0;
    meter.max=total;
    meter.setAttribute('aria-label','Selected file size in bytes');
    const amount=flowNode('div','flLabel');
    figure.append(meter,amount);
    flowChoices(box,p.files.map(f=>f.excerpt.path),i=>{
      const {excerpt,role}=p.files[i];
      meter.value=excerpt.size;
      amount.textContent=count(excerpt.size)+' of '+count(total)+' bytes';
      const size=excerpt.size<1000000?(excerpt.size/1000).toFixed(2)+' kB':(excerpt.size/1000000).toFixed(2)+' MB';
      describe(excerpt.path.split('.').pop().toUpperCase()+' · '+size,role);
      flowJSON(raw,excerpt,'File metadata · JSON');
    },0,'flList');
    box.append(figure,reading);
  }else if(p.visual==='art'){
    const image=flowNode('img','');
    image.decoding='async';
    figure.append(image);
    flowChoices(box,p.works.map(w=>w.data.date_display+' · '+w.data.title.split(',')[0]),i=>{
      const {image:src,alt,data}=p.works[i];
      image.alt=alt;
      image.src=src;
      describe(data.title,data.artist_title+' · '+data.date_display+' · '+data.medium_display);
      // The shared profile caption credits the museum, collection and reproduction.
      flowJSON(raw,data,'Artwork fields · JSON');
    });
    box.append(figure,reading);
  }else if(p.visual==='palette'){
    const palette=flowNode('div','flChoices flPalette');
    const source=flowNode('code','');
    source.hidden=true;
    flowChoices(box,['Coral','Sage','Plum'],i=>{
      const data=p.palettes[i];
      palette.replaceChildren();
      source.hidden=true;
      data.result.forEach(rgb=>{
        const hex='#'+rgb.map(c=>c.toString(16).padStart(2,'0')).join('').toUpperCase();
        const swatch=flowNode('button','',hex);
        swatch.type='button';
        swatch.setAttribute('aria-label','Copy '+hex);
        swatch.style.setProperty('--swatch',hex);
        swatch.onclick=()=>{
          source.textContent=hex;
          source.hidden=true;
          copyText(swatch,source);
        };
        palette.append(swatch);
      });
      flowJSON(raw,data,'Palette · JSON');
    });
    box.append(palette,source);
  }else if(p.visual==='network'){
    const route=flowNode('div','flRoute');
    const items=flowNode('div','');
    let selected=0;
    flowChoices(box,['Search','Receipt','Catalogue'],i=>{
      const stage=p.flow[i];
      route.textContent=['Buyer app → Network','Network → Buyer app','Seller app → Buyer app'][i];
      items.replaceChildren();
      if(stage.products){
        flowChoices(items,stage.products.map(item=>item.display),j=>{
          selected=j;
          const item=stage.products[j],data=item.excerpt;
          const measure=data.quantity.unitized.measure;
          const unit=({millilitre:'ml',litre:'L',kilogram:'kg'})[measure.unit]||measure.unit;
          describe('₹'+count(Number(data.price.value))+' · '+measure.value+' '+unit,item.display+' · '+data.category_id);
          flowJSON(raw,data,stage.path+' · Item JSON');
        },selected,'flList');
      }else if(stage.excerpt){
        describe('Request groceries',stage.text);
        flowJSON(raw,stage.excerpt,stage.path+' · Request JSON');
      }else{
        describe('Request received',stage.text);
        // No acknowledgement payload accompanies the reference exchange.
        raw.replaceChildren(flowNode('p','flLabel','Protocol note'),flowNode('p','','The example log contains no receipt payload. Select Catalogue to inspect the seller’s response.'));
      }
    },2);
    box.append(route,items,reading);
  }else if(p.visual==='mandi'){
    const prices=[...new Set(p.trades.map(t=>t[1]))].sort((a,b)=>a-b);
    const weights=prices.map(price=>p.trades.filter(t=>t[1]===price).map(t=>t[0]));
    const peak=Math.max(...weights.map(row=>row.length));
    const mode=weights.findIndex(row=>row.length===peak);
    const bars=flowNode('div','');
    let selected=mode;
    flowChoices(box,['₹ per kg','₹ per quintal'],u=>{
      const unit=u?'quintal':'kg',scale=u?100:1;
      const labels=prices.map(price=>'₹'+count(price*scale));
      bars.replaceChildren();
      const buttons=flowChoices(bars,labels,i=>{
        selected=i;
        const row=weights[i],n=row.length;
        describe(labels[i]+' / '+unit,n+' of '+p.trades.length+' trades at this price ('+row.join(' + ')+' kg). '+
          labels[mode]+' is the modal price because it occurred most often.');
        flowJSON(raw,{
          unit:'INR/'+unit,
          min_price:prices[0]*scale,
          modal_price:prices[mode]*scale,
          max_price:prices[prices.length-1]*scale,
          selected_price:prices[i]*scale,
          trades_kg:row
        },'Calculated example · JSON');
      },selected,'flBars');
      buttons.forEach((button,i)=>{
        const n=weights[i].length;
        button.style.setProperty('--h',(80*n/peak)+'px');
        button.setAttribute('aria-label',labels[i]+' per '+unit+', '+n+(n===1?' trade':' trades'));
      });
    });
    box.append(flowNode('div','flLabel','Trades by price · 1 quintal = 100 kg'),bars,reading);
  }
}
