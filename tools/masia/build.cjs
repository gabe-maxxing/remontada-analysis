/* Run from the repository root. Deployment serves the checked-in web directory. */
const fs=require('node:fs'),path=require('node:path');
const {createCanvas}=require('@napi-rs/canvas');
const cv=createCanvas(1,1);
const geom=require('./projection.cjs')(cv);
if(geom.edges!==11264 || geom.vertices!==2048)throw Error('Invalid 11-cube');
const read=f=>fs.readFileSync(path.join(__dirname,f),'utf8');
const data=JSON.parse(read('scores.json'));
const pts=vs=>vs.map(p=>p.map(x=>+x.toFixed(2)).join(',')).join(' ');
for(let s of Object.values(data.arms)){
  let cap=(s.bounds.idf1-data.axes[0].baseline)/(data.axes[0].target-data.axes[0].baseline);
  const [range,shift]=geom.overlay(data.axes.map(a=>s.progress[a.key]),cap);
  s.range=pts(range);s.shift=pts([shift]);s.gain=s.progress;delete s.progress
}
for(const mode of ['orbit','layers']){
  for(const px of [680,1200]){
    geom.render(mode,px);
    fs.writeFileSync('web/'+mode+'-'+px+'.webp',cv.toBuffer('image/webp',74));
  }
}
let html=read('page.html').replace('@@DATA@@',JSON.stringify(data)).replace('@@SLICE@@',pts(geom.slice));
for(let [n,v] of [['START',geom.base],['GOAL',geom.goal]]){
  html=html.replaceAll('@@'+n+'@@',pts([v]))
}
fs.writeFileSync('web/index.html',html)
