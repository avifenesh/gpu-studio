// Only fixed markup reaches Chromium. User input is text or a local raster.
const fs = require("node:fs");
const { spawn } = require("node:child_process");
const { once } = require("node:events");
const sharp = require("sharp");
const { chromium } = require("playwright-core");
const p = JSON.parse(fs.readFileSync(0, "utf8"));
const { width, height } = p;

async function image() {
  if (!p.file) throw Error("Choose a source image");
  const base = sharp(p.file).rotate().resize(width, height, {
    fit: p.fit === "contain" ? "contain" : "cover",
    background: { r: 0, g: 0, b: 0, alpha: 0 },
  }).modulate({brightness: p.brightness ?? 1, saturation: p.saturation ?? 1});
  if (p.overlay) {
    const logo = await sharp(p.overlay).resize(width, height, { fit:"inside", withoutEnlargement:true }).png().toBuffer();
    base.composite([{input:logo, gravity:"centre"}]);
  }
  await base.png().toFile("design.png");
}
async function design() {
  if (typeof p.title !== "string" || !p.title.trim()) throw Error("A title is required");
  const browser = await chromium.launch({
    executablePath: process.env.STUDIO_CHROME,
    args: ["--disable-gpu","--disable-background-networking"]
  });
  let video;
  try {
    const page = await browser.newPage({ viewport:{width,height}, offline:true });
    await page.route("**/*", r => r.abort());
    await page.setContent(`<!doctype html><html><meta charset="utf-8"><style>
    *{box-sizing:border-box}body{margin:0;background:var(--base);font-family:'Noto Sans','Arial',sans-serif;color:white}
    svg,img,aside{width:100vw;height:100vh;inset:0;position:absolute}img{object-fit:cover}aside{background:linear-gradient(0deg,#090a12ee,transparent)}
    article{position:absolute;bottom:12vh;left:9vw;width:82vw}
    h1{margin:0;font-size:10vmin;letter-spacing:-.035em;line-height:1.1;overflow-wrap:anywhere;white-space:pre-line}
    p{font-size:4vmin;margin:3vmin 0 0;line-height:1.4;overflow-wrap:anywhere}
    p:empty{display:none}i{display:block;height:1vmin;width:10vmin;margin-bottom:4vmin;background:var(--accent)}
    </style><svg viewBox="0 0 1000 1000" preserveAspectRatio="xMaxYMin slice"><g fill="none" stroke="var(--accent)" stroke-width="1.8"></g></svg>
    <aside></aside><article><i></i><h1 dir="auto"></h1><p dir="auto"></p></article></html>`);
    if (p.file) {
      const img = await sharp(p.file).rotate().resize(width,height).jpeg().toBuffer();
      await page.evaluate(async url => {
        const el = new Image(); el.src=url;await el.decode();document.body.prepend(el);
      }, "data:image/jpeg;base64," + img.toString("base64"));
    }
    await page.addScriptTag({path:require.resolve("gsap/dist/gsap.min.js")});
    await page.evaluate(async ({title, subtitle, accent, background})=>{
      const color = c => { if (!/^#[0-9a-f]{6}$/i.test(c)) throw Error("Use #rrggbb colors");return c };
      document.body.style.setProperty("--accent",color(accent ?? "#ff7048"));
      document.body.style.setProperty("--base",color(background ?? "#161b27"));
      const g = document.querySelector("g");
      for (let i=0;i<29;i++){
        const c=document.createElementNS(g.namespaceURI,"circle");
        c.setAttribute("cx",855+i*3);c.setAttribute("cy",112+i*1.8);c.setAttribute("r",72+i*9);
        g.append(c);
      }
      document.querySelector("h1").textContent=title;
      document.querySelector("p").textContent=subtitle ?? "";
      await document.fonts.ready;
      if(document.querySelector("article").offsetHeight>innerHeight*.78) throw Error("Text exceeds the safe area. Shorten it or change the aspect ratio.");
      window.tl = gsap.timeline({ paused:true }).from("article",{duration:.32,opacity:0,y:innerHeight*.055,ease:"power3.out"},0)
        .to("g",{rotation:18,transformOrigin:"center",duration:1,ease:"none"},0);
    },p);
    if(p.action==="card"){
      await page.evaluate(()=>{window.tl.seek(1)});
      await page.screenshot({path:"design.png"});
      return;
    }
    const count=Math.ceil((p.seconds??3)*30);
    video=spawn("ffmpeg",["-nostdin","-v","error","-f","image2pipe","-framerate","30","-i","pipe:0","-an","-c:v","libx264","-pix_fmt","yuv420p","-movflags","+faststart","motion.mp4"],{stdio:["pipe","ignore","inherit"]});
    const exit=once(video,"close");
    for(let i=0;i<count;i++){
      await page.evaluate(t=>{window.tl.progress(t)},(i+1)/count);
      if(!video.stdin.write(await page.screenshot({type:"png"}))) await once(video.stdin,"drain");
    }
    video.stdin.end();
    if((await exit)[0]!==0)throw Error("Video encoding failed");
  }finally{
    if(video && video.exitCode===null)video.kill();
    await browser.close();
  }
}
(p.action==="image"?image():design()).catch(e=>{console.error(e.message);process.exitCode=1});
