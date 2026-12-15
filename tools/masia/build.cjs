/* Run from the repository root. Deployment serves the checked-in web directory. */
const fs=require('node:fs'),path=require('node:path');
const {createCanvas,loadImage}=require('@napi-rs/canvas');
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
    fs.writeFileSync('web/'+mode+'-'+px+'.avif',cv.toBuffer('image/avif',{quality:30,alphaQuality:85,speed:5,threads:3}));
    fs.writeFileSync('web/'+mode+'-'+px+'.webp',cv.toBuffer('image/webp',74));
  }
}
let html=read('page.html').replace('@@DATA@@',JSON.stringify(data)).replace('@@SLICE@@',pts(geom.slice));
for(let [n,v] of [['START',geom.base],['GOAL',geom.goal]]){
  html=html.replaceAll('@@'+n+'@@',pts([v]))
}
fs.writeFileSync('web/index.html',html)

async function covers(){
  // Resample the existing local originals once, independently of page visits.
  for(const [src,file,w,h] of [
    ['para-leo/para-leo.png','para-leo/cover',1080,1350],
    ['para-leo/para-leo.png','para-leo/cover-small',540,675],
    ['compound/preview.jpg','compound/poster',540,960]
  ]){
    const target=createCanvas(w,h), c=target.getContext('2d');
    c.imageSmoothingQuality='high';
    c.drawImage(await loadImage('web/'+src),0,0,w,h);
    fs.writeFileSync('web/'+file+'.webp',target.toBuffer('image/webp',88))
  }
  // The social card is fetched by link preview clients only.
  const share=createCanvas(1200,630),c=share.getContext('2d');
  c.fillStyle='#050507';c.fillRect(0,0,1200,630);
  for(let i=0;i<12;i++){
    c.fillStyle=i%2?'#004D980b':'#A5004408';c.fillRect(i*100,0,100,630)
  }
  c.drawImage(await loadImage('web/orbit-1200.webp'),563,-21,672,672);
  for(let i=0;i<4;i++){c.fillStyle=i%2?'#ed286f':'#238aff';c.fillRect(68+11*i,125,8,27)}
  function write(txt,x,y,font,color){c.font=font;c.fillStyle=color;c.fillText(txt,x,y)}
  write('REMONTADA ANALYSIS',135,148,'bold 24px "Liberation Mono", monospace','#9cdafa');
  write('La Masia',63,282,'bold 98px "Liberation Sans", sans-serif','#fbfbfa');
  write('XI',500,282,'italic 100px "Liberation Serif", serif','#fbfbfa');
  write('Tracking football players',68,361,'37px "Liberation Sans", sans-serif','#c8d2e8');
  write('in eleven dimensions',68,406,'37px "Liberation Sans", sans-serif','#c8d2e8');
  write('KAOLY  /  BARCA.CORVUS.GENT',68,511,'bold 22px "Liberation Mono", monospace','#a8b7cc');
  fs.writeFileSync('web/share.jpg',share.toBuffer('image/jpeg',90))
}
covers().catch(error=>{console.error(error);process.exitCode=1});
