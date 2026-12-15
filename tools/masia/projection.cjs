/* Each mask names a corner. An edge changes one bit. Projection basis, topology
   and depth are independent of time. Only the screen orientation moves. */
function orbitPlot(canvas) {
  const N=11, size=1<<N, all=size-1, tau=2*Math.PI;
  const X=new Float64Array(size),Y=new Float64Array(size),Z=new Float64Array(size);
  const vectors=[],order=[3,0,9,7,5,4,10,8,2,6,1];
  const unit=2*300*Math.sin(Math.PI/22);
  for(let i=0;i<N;i++){
    const a=order[i]*Math.PI/N-5*Math.PI/N;
    vectors.push([unit*Math.cos(a-.61),unit*Math.sin(a-.61),Math.sin(3*a+.42)]);
  }
  for(const [x,y,z] of vectors){X[0]-=x/2;Y[0]-=y/2;Z[0]-=z/2}
  let deepest=0;
  for(let i=1;i<size;i++){
    let bit=i&-i, p=i^bit, v=vectors[31-Math.clz32(bit)];
    X[i]=X[p]+v[0];Y[i]=Y[p]+v[1];Z[i]=Z[p]+v[2];
    deepest=Math.max(deepest,Z[i]);
  }
  function hull(points) {
    points.sort((a,b)=>a[0]-b[0]||a[1]-b[1]);
    function half(a){
      let out=[];
      for(let v of a){
        while(out.length>=2){
          let b=out[out.length-1],c=out[out.length-2];
          if((b[0]-c[0])*(v[1]-c[1])-(b[1]-c[1])*(v[0]-c[0])>1e-6)break;
          out.pop()
        }
        out.push(v)
      }
      out.pop();return out
    }
    return half(points).concat(half(points.reverse()))
  }
  const rings=Array.from({length:12},()=>[]),outline=[],upper=[],sides=[];
  let edges=0;
  const tone=['#ff3e80','#358bff','#97b4db','#edbb00'];
  const batches=Array.from({length:4},()=>Array.from({length:7},()=>[]));
  for(let i=0;i<size;i++){
    let count=0,pt=[X[i],Y[i]];
    outline.push(pt);if(!(i&1))upper.push(pt);
    for(let j=0;j<N;j++){
      if(i&(1<<j)){count++;continue}
      let p=i|(1<<j),z=(Z[i]+Z[p])/(2*deepest);
      let band=z<0?0:z<.32?1:z<.5?2:z<.65?3:z<.78?4:z<.9?5:6;
      batches[j<4?0:j<7?1:j<10?2:3][band].push(i,p);edges++
    }
    rings[count].push(pt)
  }
  const shell=hull(outline),slice=hull(upper);
  for(let i=1;i<N;i++)sides.push(hull(rings[i]));
  const c=canvas.getContext('2d');
  function path(poly,color,width,fill) {
    c.beginPath();for(let i=0;i<poly.length;i++)c[i?'lineTo':'moveTo'](...poly[i]);
    c.closePath();if(fill){c.fillStyle=fill;c.fill()}
    c.strokeStyle=color;c.lineWidth=width;c.stroke()
  }
  function dot(x,y,r,colour){c.fillStyle=colour;c.beginPath();c.arc(x,y,r,0,tau);c.fill()}
  function circle(x,y,r,colour,width=1){c.beginPath();c.arc(x,y,r,0,tau);c.strokeStyle=colour;c.lineWidth=width;c.stroke()}
  function background(mode){
    c.clearRect(-350,-350,700,700);
    let glow=c.createRadialGradient(0,0,0,0,0,310);
    glow.addColorStop(0,'#1b2b52');glow.addColorStop(.83,'#0e1128');glow.addColorStop(1,'#080914');
    path(shell,'#788ebe88',1,glow);
    c.save();c.globalCompositeOperation='lighter';
    if(mode==='orbit'){
      for(let b=0;b<7;b++)for(let g=0;g<4;g++){
        const pairs=batches[g][b];
        c.beginPath();
        for(let i=0;i<pairs.length;i+=2){
          let p=pairs[i],q=pairs[i+1];c.moveTo(X[p],Y[p]);c.lineTo(X[q],Y[q])
        }
        c.globalAlpha=[.016,.031,.065,.125,.31,.57,.88][b]*(g===3?.45:1);
        c.strokeStyle=tone[g];c.lineWidth=[.68,.78,.85,1.05,1.25,1.45,1.9][b];c.stroke()
      }
      for(let i=0;i<size;i++)if(Z[i]>.66*deepest){
        c.globalAlpha=.9;dot(X[i],Y[i],Z[i]>.82*deepest?2.45:1.55,'#cbeaff')
      }
    }else{
      for(let i=0;i<sides.length;i++){
        const s=sides[i],colour=i<5?'#ff4286':'#42aaff';
        path(s,colour+'cd',1.45,colour+'0b');
        for(const v of s)dot(...v,2.4,colour)
      }
      for(let i=0;i<size;i++)dot(X[i],Y[i],1.2,'#83bcff66')
    }
    c.restore();
    for(let i=0;i<shell.length;i++){
      const p=shell[i],q=shell[(i+1)%shell.length];
      let v=vectors.findIndex(([a,b])=>Math.abs(a*(q[1]-p[1])-b*(q[0]-p[0]))<.001);
      c.strokeStyle=tone[v<4?0:v<7?1:v<10?2:3];c.lineWidth=1.85;
      c.beginPath();c.moveTo(...p);c.lineTo(...q);c.stroke();
      dot(...p,2.55,'#e1eaff')
    }
  }
  let memo,previous='';
  function render(mode,px){
    canvas.width=canvas.height=px;
    c.setTransform(px/700,0,0,px/700,px/2,px/2);
    background(mode);
  }
  function overlay(values,limit){
    let ox=X[0],oy=Y[0],unknown=[];
    for(let j=0;j<N;j++){
      const [x,y]=vectors[j],p=values[j];
      if(p==null)unknown.push([x,y]);
      else{ox+=p*x;oy+=p*y}
    }
    let corners=[[ox,oy]];
    for(let [x,y] of unknown)corners.push(...corners.map(([a,b])=>[a+x,b+y]));
    if(corners.length!==8)throw Error('Expected three unknown axes');
    return [hull(corners),[limit*vectors[0][0],limit*vectors[0][1]]]
  }
  return {render,overlay,slice,edges,vertices:size,base:[X[0],Y[0]],goal:[X[all],Y[all]]}
}
module.exports=orbitPlot
