const color=h=>[parseInt(h.slice(1,3),16)/255,parseInt(h.slice(3,5),16)/255,parseInt(h.slice(5,7),16)/255];
const hex=(h,f)=>'#'+color(h).map(v=>Math.round(Math.min(1,v*f)*255).toString(16).padStart(2,'0')).join('');
export class Renderer2D{
 constructor(canvas,game){this.canvas=canvas;this.ctx=canvas.getContext('2d');this.game=game;this.drawCalls=0}
 render(){const {canvas:c,ctx:g,game}=this,w=c.width,h=c.height,[wx,wz]=game.ir.area,s=Math.min(w/wx,h/wz)*.91;g.fillStyle='#101722';g.fillRect(0,0,w,h);g.save();g.translate(w/2,h/2);g.scale(s,s);g.fillStyle=game.ir.ground;g.fillRect(-wx/2,-wz/2,wx,wz);g.strokeStyle='#ffffff12';g.lineWidth=1/s;g.beginPath();for(let x=Math.ceil(-wx/2);x<wx/2;x+=2){g.moveTo(x,-wz/2);g.lineTo(x,wz/2)}for(let z=Math.ceil(-wz/2);z<wz/2;z+=2){g.moveTo(-wx/2,z);g.lineTo(wx/2,z)}g.stroke();for(const e of game.entities){const [a,_,b]=e.spec.size;g.fillStyle='#00000038';g.fillRect(e.x-a/2+.12,e.z-b/2+.15,a,b);g.fillStyle=e.spec.color;if(e.spec.shape==='ball'){g.beginPath();g.ellipse(e.x,e.z,a/2,b/2,0,0,Math.PI*2);g.fill()}else g.fillRect(e.x-a/2,e.z-b/2,a,b);if(e===game.player){g.strokeStyle='#fff';g.lineWidth=2/s;g.strokeRect(e.x-a/2,e.z-b/2,a,b)}}g.restore();this.drawCalls=game.entities.length+2}
}
// WebGL2: shared primitive geometry, per-instance position/scale/color, two actor batches.
const VS=`#version 300 es
precision highp float;
layout(location=0) in vec3 p;
layout(location=1) in vec3 n;
layout(location=2) in vec3 offset;
layout(location=3) in vec3 scale;
layout(location=4) in vec3 tint;
uniform mat4 vp;
out vec3 col;
void main(){vec3 normal=normalize(n/scale);float l=0.48+0.52*max(0.,dot(normal,normalize(vec3(-0.4,0.9,0.65))));col=tint*l;gl_Position=vp*vec4(p*scale+offset,1.);}`;
const FS=`#version 300 es
precision highp float;
in vec3 col;out vec4 outColor;void main(){outColor=vec4(col,1.);}`;
function shader(gl,type,code){const s=gl.createShader(type);gl.shaderSource(s,code);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));return s}
function box(){const v=[];for(const [normal,u,t] of [[[1,0,0],[0,0,-1],[0,1,0]],[[-1,0,0],[0,0,1],[0,1,0]],[[0,1,0],[1,0,0],[0,0,-1]],[[0,-1,0],[1,0,0],[0,0,1]],[[0,0,1],[1,0,0],[0,1,0]],[[0,0,-1],[-1,0,0],[0,1,0]]])for(const [a,b] of [[-1,-1],[1,-1],[1,1],[-1,-1],[1,1],[-1,1]])v.push(...normal.map((x,i)=>(x+a*u[i]+b*t[i])/2),...normal);return v}
function sphere(){const v=[];const p=(i,j)=>{const a=i*Math.PI/12,b=j*2*Math.PI/20;return [Math.sin(a)*Math.cos(b),Math.cos(a),Math.sin(a)*Math.sin(b)]};for(let i=0;i<12;i++)for(let j=0;j<20;j++)for(const [a,b] of [[i,j],[i+1,j+1],[i+1,j],[i,j],[i,j+1],[i+1,j+1]]){const n=p(a,b);v.push(...n.map(x=>x/2),...n)}return v}
const sub=(a,b)=>a.map((x,i)=>x-b[i]),norm=a=>{const l=Math.hypot(...a);return a.map(x=>x/l)},cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
function look(eye,at){const z=norm(sub(eye,at)),x=norm(cross([0,1,0],z)),y=cross(z,x);return [x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(x,eye),-dot(y,eye),-dot(z,eye),1]}
function persp(fov,aspect,near,far){const f=1/Math.tan(fov/2);return [f/aspect,0,0,0,0,f,0,0,0,0,(far+near)/(near-far),-1,0,0,2*far*near/(near-far),0]}
function mul(a,b){const m=new Float32Array(16);for(let j=0;j<4;j++)for(let i=0;i<4;i++)for(let k=0;k<4;k++)m[j*4+i]+=a[k*4+i]*b[j*4+k];return m}
export class Renderer3D{
 constructor(canvas,game){this.canvas=canvas;this.game=game;const g=this.gl=canvas.getContext('webgl2',{antialias:true,alpha:false});if(!g)throw Error('WebGL2 unavailable');const p=this.program=g.createProgram();g.attachShader(p,shader(g,g.VERTEX_SHADER,VS));g.attachShader(p,shader(g,g.FRAGMENT_SHADER,FS));g.linkProgram(p);if(!g.getProgramParameter(p,g.LINK_STATUS))throw Error(g.getProgramInfoLog(p));this.vp=g.getUniformLocation(p,'vp');this.batches={box:this.batch(box()),ball:this.batch(sphere())};this.drawCalls=0;g.enable(g.DEPTH_TEST);g.clearColor(.055,.08,.12,1);this.cachedColors=new Map();}
 batch(vertices){const g=this.gl,vao=g.createVertexArray();g.bindVertexArray(vao);const b=g.createBuffer();g.bindBuffer(g.ARRAY_BUFFER,b);g.bufferData(g.ARRAY_BUFFER,new Float32Array(vertices),g.STATIC_DRAW);for(let i=0;i<2;i++){g.enableVertexAttribArray(i);g.vertexAttribPointer(i,3,g.FLOAT,false,24,i*12)}const instance=g.createBuffer();g.bindBuffer(g.ARRAY_BUFFER,instance);for(let i=0;i<3;i++){g.enableVertexAttribArray(i+2);g.vertexAttribPointer(i+2,3,g.FLOAT,false,36,i*12);g.vertexAttribDivisor(i+2,1)}g.bindVertexArray(null);return {vao,instance,n:vertices.length/6,data:new Float32Array(9*64),count:0,capacity:0}}
 push(b,x,y,z,s,c){if(b.count*9===b.data.length){const d=new Float32Array(b.data.length*2);d.set(b.data);b.data=d}const i=b.count++*9;b.data[i]=x;b.data[i+1]=y;b.data[i+2]=z;b.data.set(s,i+3);b.data.set(c,i+6)}
 rgb(h){if(!this.cachedColors.has(h))this.cachedColors.set(h,color(h));return this.cachedColors.get(h)}
 render(){const g=this.gl,c=this.canvas,game=this.game,[w,h]=game.ir.area;const aspect=c.width/c.height,span=Math.max(w/aspect,h,w*.65),distance=span*1.25;const view=look([0,distance*.90,distance*.72],[0,0,0]);const projection=persp(Math.PI/3,aspect,.1,distance*5+100);g.viewport(0,0,c.width,c.height);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);g.useProgram(this.program);g.uniformMatrix4fv(this.vp,false,mul(projection,view));this.drawCalls=0;const changed=this.lastVersion!==game.renderVersion;if(changed){this.lastVersion=game.renderVersion;for(const b of Object.values(this.batches))b.count=0;
 this.push(this.batches.box,0,-.15,0,[w,.3,h],this.rgb(game.ir.ground));for(const e of game.entities){const s=e.spec.size;this.push(this.batches[e.spec.shape],e.x,s[1]/2,e.z,s,this.rgb(e.spec.color))}}
 for(const b of Object.values(this.batches)){if(!b.count)continue;g.bindVertexArray(b.vao);g.bindBuffer(g.ARRAY_BUFFER,b.instance);if(changed){if(b.capacity<b.data.length){b.capacity=b.data.length;g.bufferData(g.ARRAY_BUFFER,b.capacity*4,g.DYNAMIC_DRAW)}g.bufferSubData(g.ARRAY_BUFFER,0,b.data,0,b.count*9)}g.drawArraysInstanced(g.TRIANGLES,0,b.n,b.count);this.drawCalls++}g.bindVertexArray(null)}
}
// Isometric Canvas fallback. A visual fallback, not a GPU performance equivalent.
export class RendererIso{
 constructor(canvas,game){this.canvas=canvas;this.game=game;this.ctx=canvas.getContext('2d');if(!this.ctx)throw Error('Canvas unavailable');this.drawCalls=0;this.fallback=true;this.version=-1;this.sorted=[]}
 render(){const {canvas:c,ctx:g,game}=this,[w,h]=game.ir.area,s=Math.min(c.width/(w+h*.54),c.height/(h*.57+w*.22))*.82;const proj=(x,y,z)=>[c.width/2+s*(x-z*.54),c.height/2+s*(z*.57+x*.22-y*.88)];const poly=(verts,fill)=>{g.beginPath();verts.forEach((p,i)=>i?g.lineTo(...p):g.moveTo(...p));g.closePath();g.fillStyle=fill;g.fill()};g.fillStyle='#101722';g.fillRect(0,0,c.width,c.height);poly([proj(-w/2,0,-h/2),proj(w/2,0,-h/2),proj(w/2,0,h/2),proj(-w/2,0,h/2)],game.ir.ground);if(this.version!==game.renderVersion){this.sorted=[...game.entities].sort((a,b)=>(a.z+a.x*.4)-(b.z+b.x*.4));this.version=game.renderVersion}for(const e of this.sorted){const [a,b,d]=e.spec.size,x=e.x,z=e.z,col=e.spec.color;if(e.spec.shape==='ball'){const p=proj(x,b/2,z);g.beginPath();g.ellipse(p[0],p[1],Math.max(1,s*a/2),Math.max(1,s*b*.44),0,0,Math.PI*2);g.fillStyle=col;g.fill();continue}const p=(i,j,k)=>proj(x+i*a/2,j*b,z+k*d/2);poly([p(-1,0,1),p(1,0,1),p(1,1,1),p(-1,1,1)],hex(col,.68));poly([p(1,0,-1),p(1,0,1),p(1,1,1),p(1,1,-1)],hex(col,.82));poly([p(-1,1,-1),p(1,1,-1),p(1,1,1),p(-1,1,1)],col)}this.drawCalls=game.entities.length+1}
}
