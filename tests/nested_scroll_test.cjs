const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');

class Element {
    constructor(overflowY='visible',height=200) {
        const classes=new Set();
        this.classList={add:x=>classes.add(x),remove:x=>classes.delete(x),[Symbol.iterator]:()=>classes[Symbol.iterator]()};
        this.style={overflowY,overflowX:'visible',overscrollBehaviorY:'contain',overscrollBehaviorX:'auto'};
        this.scrollHeight=height;this.clientHeight=200;this.scrollWidth=this.clientWidth=300;
        this.scrollTop=this.scrollLeft=0;
    }
    addEventListener() {} removeEventListener() {} hasAttribute() {return false;}
}
class Window {addEventListener() {} removeEventListener() {}}
const window=new Window();
Object.assign(window,{scrollX:0,scrollY:0,innerWidth:800,innerHeight:600,
    matchMedia:()=>({matches:false}),getComputedStyle:el=>el.style});
const root=new Element('visible',4000);root.clientHeight=600;
const document={documentElement:root,body:root,addEventListener(){}};
const context={window,document,navigator:{userAgent:'test'},HTMLElement:Element,Window,
    ResizeObserver:class{observe(){}disconnect(){}},requestAnimationFrame:()=>1,cancelAnimationFrame(){},setTimeout,clearTimeout,URL,Date};
vm.createContext(context);
for(const file of ['lenis.min.js','lenis-init.js']) {
    vm.runInContext(fs.readFileSync(path.join(__dirname,'../frontend/static/js',file),'utf8'),context);
}
// Execute the shipped scroll handler, with the same overflow properties as dialogs and result panes.
const content=new Element(),pane=new Element('auto',1800);
function wheel(elements,deltaY) {
    let prevented=false,scroll=null;
    window.lenis.scrollTo=to=>{scroll=to;};
    window.lenis.onVirtualScroll({deltaX:0,deltaY,event:{type:'wheel',cancelable:true,
        composedPath:()=>elements,preventDefault(){prevented=true;}}});
    return {prevented,scroll};
}
assert.deepEqual(wheel([content,pane,root],100),{prevented:false,scroll:null},
    'Wheel input must remain native inside a scrollable dialog or result pane.');
pane.scrollTop=pane.scrollHeight-pane.clientHeight;
assert.deepEqual(wheel([content,pane,root],100),{prevented:false,scroll:null},
    'A pane with overscroll containment must not scroll the page at its bottom edge.');
assert.deepEqual(wheel([content,root],100),{prevented:true,scroll:100},
    'Ordinary page scrolling should still use the smooth-scroll handler.');
console.log('3 nested-scroll checks passed using the shipped Lenis bundle and initializer.');
