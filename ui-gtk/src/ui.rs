use drop_core::config::Config;
use drop_core::hover::{HoverController, PointerSample as CorePointer};
use drop_core::sensors::SystemSampler;
use gtk4::prelude::*;
use gtk4::{glib, Application, ApplicationWindow, DrawingArea};
use std::cell::RefCell;
use std::rc::Rc;
use std::time::Instant;

const APP_ID: &str = "io.github.eskiani.drop-monitor";

pub fn run() {
    let app = Application::builder().application_id(APP_ID).build();
    app.connect_activate(build_ui);
    app.run();
}

fn build_ui(app: &Application) {
    let cfg = Config::from_env_with_dotenv();
    let sampler = Rc::new(RefCell::new(SystemSampler::new()));
    let hover = Rc::new(RefCell::new(HoverController::new(cfg.clone())));
    let t0 = Instant::now();
    let now = move || t0.elapsed().as_secs_f64();

    let win = ApplicationWindow::builder()
        .application(app)
        .title("Drop-Monitor")
        .decorated(false)
        .resizable(false)
        .build();

    win.set_default_size(170, 720);

    let area = DrawingArea::new();
    area.set_content_width(170);
    area.set_content_height(720);
    win.set_child(Some(&area));

    // state
    let state = Rc::new(RefCell::new(UiState::new(cfg.clone())));
    {
        let st = state.clone();
        let sampler = sampler.clone();
        area.set_draw_func(move |_area, cr, w, h| {
            st.borrow().draw(cr, w as f64, h as f64);
        });
    }

    // tick: sample + animate + redraw
    {
        let st = state.clone();
        let sampler = sampler.clone();
        let area = area.clone();
        glib::timeout_add_local(std::time::Duration::from_millis(cfg.frame_interval_ms), move || {
            let mut st = st.borrow_mut();
            st.animate_step();
            // sample on interval
            if st.last_sample.elapsed().as_millis() as u64 >= st.cfg.stats_interval_ms {
                let mut sm = sampler.borrow_mut();
                let cpu = sm.sample_cpu();
                let mem = sm.sample_memory();
                let gpu = sm.sample_gpu();
                let (net, disk) = sm.sample_network_and_disk();
                st.apply(cpu, mem, gpu, net, disk);
                st.last_sample = Instant::now();
            }
            area.queue_draw();
            glib::ControlFlow::Continue
        });
    }

    // hover poll (basic): reveal on enter, hide on leave-after-grace using GTK hover
    {
        let st = state.clone();
        let hover = hover.clone();
        let nowc = now.clone();
        let motion = gtk4::EventControllerMotion::new();
        let st2 = st.clone(); let hover2 = hover.clone(); let now2 = nowc.clone();
        motion.connect_enter(move |_,_,_| {
            let ts = now2();
            let mut h = hover2.borrow_mut();
            let open = h.update(CorePointer{ x:Some(1), y:Some(1), inside:true, trusted:true, timestamp:ts });
            st2.borrow_mut().set_open(open);
        });
        let st3 = st.clone(); let hover3 = hover.clone(); let now3 = nowc.clone();
        motion.connect_leave(move |_| {
            let ts = now3();
            let mut h = hover3.borrow_mut();
            let open = h.update(CorePointer{ x:None, y:None, inside:false, trusted:true, timestamp:ts });
            let st4 = st3.clone(); let hover4 = hover3.clone(); let now4 = now3.clone();
            glib::timeout_add_local(std::time::Duration::from_millis(850), move || {
                let ts = now4();
                let open = hover4.borrow_mut().update(CorePointer{ x:None, y:None, inside:false, trusted:true, timestamp:ts });
                st4.borrow_mut().set_open(open);
                glib::ControlFlow::Break
            });
            st3.borrow_mut().set_open(open);
        });
        win.add_controller(motion);
    }

    // position right edge (best-effort on X11/Wayland)
    win.present();
}

struct Gauge { frac:f64, target:f64, text:String, color:(f64,f64,f64), color2:(f64,f64,f64), kind:&'static str }
impl Gauge {
    fn new(kind:&'static str, color:(f64,f64,f64), color2:(f64,f64,f64)) -> Self { Self{frac:0.0,target:0.0,text:String::new(),color,color2,kind} }
    fn set(&mut self, frac:f64, text:String){ self.target = frac.clamp(0.0,1.0); self.text=text; }
    fn step(&mut self, ease:f64, snap:f64){ let d=self.target-self.frac; self.frac = if d.abs()<snap { self.target } else { self.frac + d*ease }; }
}

struct UiState {
    cfg: Config,
    cpu: Gauge, ram: Gauge, gpu: Gauge, disk: Gauge,
    net_down:f64, net_up:f64, net_down_t:f64, net_up_t:f64, net_down_text:String, net_up_text:String,
    open: bool,
    last_sample: Instant,
}
impl UiState {
    fn new(cfg: Config) -> Self {
        Self{
            cfg,
            cpu: Gauge::new("cpu",(0.34,0.83,0.78),(0.12,0.56,0.54)),
            ram: Gauge::new("ram",(0.54,0.65,1.0),(0.31,0.44,0.88)),
            gpu: Gauge::new("gpu",(1.0,0.60,0.82),(0.83,0.37,0.62)),
            disk: Gauge::new("disk",(1.0,0.77,0.43),(0.85,0.57,0.21)),
            net_down:0.0, net_up:0.0, net_down_t:0.0, net_up_t:0.0,
            net_down_text:"0.00  MB/s".into(), net_up_text:"0.00  MB/s".into(),
            open:false, last_sample: Instant::now() - std::time::Duration::from_secs(10),
        }
    }
    fn set_open(&mut self, o: bool){ self.open = o; }
    fn apply(&mut self, cpu: drop_core::sensors::CpuSample, mem: drop_core::sensors::MemorySample, gpu: drop_core::sensors::GpuSample, net: drop_core::sensors::NetworkSample, disk: drop_core::sensors::DiskSample) {
        self.cpu.set(cpu.percent/100.0, cpu.label());
        self.ram.set(mem.percent/100.0, mem.label());
        self.gpu.set(if gpu.available{gpu.percent/100.0}else{0.0}, gpu.label);
        self.net_down_t = net.down_frac; self.net_up_t = net.up_frac;
        self.net_down_text = format!("{}  MB/s", net.down_rate());
        self.net_up_text = format!("{}  MB/s", net.up_rate());
        self.disk.set(disk.activity_frac, disk.label);
    }
    fn animate_step(&mut self){
        let (ease,snap)=(self.cfg.gauge_ease, self.cfg.gauge_snap);
        self.cpu.step(ease,snap); self.ram.step(ease,snap); self.gpu.step(ease,snap); self.disk.step(ease,snap);
        for (v,t) in [(&mut self.net_down,self.net_down_t), (&mut self.net_up,self.net_up_t)] { let d=*t-*v; *v = if d.abs()<snap {*t} else {*v + d*ease}; }
    }

    fn draw(&self, cr:&gtk4::cairo::Context, w:f64, h:f64) {
        // background
        let x=20.0; let y=52.0; let ww=w-x; let hh=h-104.0; let r=18.0;
        // handle strip (visible only when collapsed)
        if !self.open {
            cr.set_source_rgba(0.34,0.83,0.78,0.25);
            let hx=8.0; let hy=h/2.0-42.0; let hw=3.0; let hhh=84.0; let rr=1.5;
            cr.new_sub_path();
            cr.arc(hx+rr, hy+rr, rr, std::f64::consts::PI, 270f64.to_radians());
            cr.arc(hx+hw-rr, hy+rr, rr, 270f64.to_radians(), 0.0);
            cr.arc(hx+hw-rr, hy+hhh-rr, rr, 0.0, 90f64.to_radians());
            cr.arc(hx+rr, hy+hhh-rr, rr, 90f64.to_radians(), 180f64.to_radians());
            cr.close_path();
            let _ = cr.fill();
        }
        cr.new_sub_path();
        cr.move_to(x+r,y);
        cr.line_to(x+ww-92.0,y);
        // right edge flush to monitor; extra stretched droplet lip.
        cr.curve_to(x+ww-18.0,y, x+ww,y-14.0, x+ww,y-44.0);
        cr.line_to(x+ww,y+hh+44.0);
        cr.curve_to(x+ww,y+hh+14.0, x+ww-18.0,y+hh, x+ww-92.0,y+hh);
        cr.line_to(x+r,y+hh);
        cr.arc(x+r,y+hh-r,r,90f64.to_radians(),180f64.to_radians());
        cr.line_to(x,y+r);
        cr.arc(x+r,y+r,r,180f64.to_radians(),270f64.to_radians());
        cr.close_path();
        cr.set_source_rgba(0.043,0.071,0.078,1.0);
        let _ = cr.fill_preserve();
        cr.set_source_rgba(0.102,0.176,0.192,1.0);
        cr.set_line_width(1.0);
        let _ = cr.stroke();

        // clock
        let clock = chrono_like();
        cr.set_source_rgba(1.0,1.0,1.0,1.0);
        cr.select_font_face("Sans", gtk4::cairo::FontSlant::Normal, gtk4::cairo::FontWeight::Bold);
        cr.set_font_size(13.0);
        let ext = cr.text_extents(&clock).unwrap();
        cr.move_to(x + ww/2.0 - ext.width()/2.0 - ext.x_bearing(), y+28.0);
        let _ = cr.show_text(&clock);

        let cx = x + ww/2.0;
        let mut cy = y + 70.0;
        for g in [&self.cpu,&self.ram,&self.gpu] {
            draw_circle(cr, cx, cy, g);
            cy += 118.0;
        }
        draw_net(cr, cx, cy, self.net_down, self.net_up, &self.net_down_text, &self.net_up_text);
        cy += 118.0;
        draw_circle(cr, cx, cy, &self.disk);
    }
}

fn chrono_like() -> String {
    // avoid chrono dep; use libc time
    use std::time::{SystemTime, UNIX_EPOCH};
    let secs = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs() as i64;
    // localtime via libc
    unsafe {
        let mut t = secs;
        let tm = libc_localtime(&mut t);
        if tm.is_null() { return "--:--:--".into(); }
        let h = (*tm).tm_hour; let m = (*tm).tm_min; let s = (*tm).tm_sec;
        format!("{:02}:{:02}:{:02}", h, m, s)
    }
}

#[repr(C)] struct Tm { tm_sec:i32, tm_min:i32, tm_hour:i32, tm_mday:i32, tm_mon:i32, tm_year:i32, tm_wday:i32, tm_yday:i32, tm_isdst:i32, _a:i64,_b:*const i8 }
extern "C" { fn localtime(t:*const i64) -> *mut Tm; }
unsafe fn libc_localtime(t:*mut i64)->*mut Tm { unsafe { localtime(t as *const i64) } }

fn draw_circle(cr:&gtk4::cairo::Context, cx:f64, cy:f64, g:&Gauge){
    let radius=27.0; let lw=6.0;
    cr.set_line_width(lw);
    cr.set_source_rgba(0.094,0.153,0.165,1.0);
    cr.arc(cx,cy,radius,0.0, std::f64::consts::PI*2.0);
    let _ = cr.stroke();

    let frac=g.frac.clamp(0.0,1.0);
    if frac>0.001 {
        let start = -std::f64::consts::PI/2.0;
        let end = start + std::f64::consts::PI*2.0*frac;
        cr.set_line_width(lw+2.2);
        cr.set_source_rgba(g.color.0,g.color.1,g.color.2,0.10);
        cr.arc(cx,cy,radius,start,end); let _=cr.stroke();
        cr.set_line_width(lw);
        cr.set_line_cap(gtk4::cairo::LineCap::Round);
        cr.set_source_rgba(g.color.0,g.color.1,g.color.2,1.0);
        cr.arc(cx,cy,radius,start,end); let _=cr.stroke();
        cr.set_line_cap(gtk4::cairo::LineCap::Butt);
    }
    // icon letter fallback (keeps simple; real icon draw can be ported 1:1 later)
    cr.set_source_rgba(g.color.0,g.color.1,g.color.2,1.0);
    cr.select_font_face("Sans", gtk4::cairo::FontSlant::Normal, gtk4::cairo::FontWeight::Bold);
    cr.set_font_size(11.0);
    let t = match g.kind {"cpu"=>"CPU","ram"=>"RAM","gpu"=>"GPU","disk"=>"DSK",_=>""};
    let ext = cr.text_extents(t).unwrap();
    cr.move_to(cx-ext.width()/2.0-ext.x_bearing(), cy+4.0); let _=cr.show_text(t);

    // percent
    let pct = format!("{}%", (g.frac*100.0).round() as i32);
    cr.set_font_size(9.8);
    let ext = cr.text_extents(&pct).unwrap();
    cr.move_to(cx-ext.width()/2.0-ext.x_bearing(), cy+radius+24.0); let _=cr.show_text(&pct);
    // value
    cr.set_font_size(9.2);
    let ext = cr.text_extents(&g.text).unwrap();
    cr.move_to(cx-ext.width()/2.0-ext.x_bearing(), cy+radius+36.0); let _=cr.show_text(&g.text);
}

fn draw_net(cr:&gtk4::cairo::Context, cx:f64, cy:f64, down:f64, up:f64, down_text:&str, up_text:&str){
    let radius=27.0; let lw=6.0;
    let c_down=(0.494,0.878,0.541); let c_up=(0.49,0.78,1.0);
    cr.set_line_width(lw); cr.set_source_rgba(0.094,0.153,0.165,1.0);
    cr.arc(cx,cy,radius,0.0,std::f64::consts::PI*2.0); let _=cr.stroke();
    let bottom = std::f64::consts::PI/2.0;
    // left = up, clockwise bottom->top
    for (frac, side_left, color) in [(up,true,c_up),(down,false,c_down)] {
        let fill = frac.clamp(0.0,1.0);
        let full = if side_left { std::f64::consts::PI } else { -std::f64::consts::PI };
        let half = full * fill;
        cr.set_line_width(lw); cr.set_source_rgba(color.0,color.1,color.2,0.10);
        if side_left { cr.arc(cx,cy,radius,bottom,bottom+full); } else { cr.arc_negative(cx,cy,radius,bottom,bottom+full); }
        let _=cr.stroke();
        if fill > 0.001 {
            cr.set_line_width(lw+2.2); cr.set_source_rgba(color.0,color.1,color.2,0.10);
            if side_left { cr.arc(cx,cy,radius,bottom,bottom+half); } else { cr.arc_negative(cx,cy,radius,bottom,bottom+half); }
            let _=cr.stroke();
            cr.set_line_width(lw); cr.set_line_cap(gtk4::cairo::LineCap::Round); cr.set_source_rgba(color.0,color.1,color.2,1.0);
            if side_left { cr.arc(cx,cy,radius,bottom,bottom+half); } else { cr.arc_negative(cx,cy,radius,bottom,bottom+half); }
            let _=cr.stroke(); cr.set_line_cap(gtk4::cairo::LineCap::Butt);
        }
    }
    // divider
    cr.set_source_rgba(0.043,0.071,0.078,1.0); cr.set_line_width(1.8);
    cr.move_to(cx, cy-radius-lw/2.0); cr.line_to(cx, cy+radius+lw/2.0); let _=cr.stroke();
    // arrows
    cr.set_line_width(1.8); cr.set_line_cap(gtk4::cairo::LineCap::Round);
    // up left
    cr.set_source_rgba(c_up.0,c_up.1,c_up.2,0.98);
    let ax=cx-7.0; cr.move_to(ax,cy+6.5); cr.line_to(ax,cy-6.5); let _=cr.stroke();
    cr.move_to(ax-3.2,cy-2.5); cr.line_to(ax,cy-6.5); cr.line_to(ax+3.2,cy-2.5); let _=cr.stroke();
    // down right
    cr.set_source_rgba(c_down.0,c_down.1,c_down.2,0.98);
    let ax=cx+7.0; cr.move_to(ax,cy-6.5); cr.line_to(ax,cy+6.5); let _=cr.stroke();
    cr.move_to(ax-3.2,cy+2.5); cr.line_to(ax,cy+6.5); cr.line_to(ax+3.2,cy+2.5); let _=cr.stroke();

    // labels
    cr.select_font_face("Sans", gtk4::cairo::FontSlant::Normal, gtk4::cairo::FontWeight::Bold);
    cr.set_font_size(9.2);
    let y0 = cy + radius + 24.0;
    for (txt, color, yy) in [(up_text,c_up,y0),(down_text,c_down,y0+12.0)] {
        cr.set_source_rgba(color.0,color.1,color.2,0.98);
        let ext = cr.text_extents(txt).unwrap();
        cr.move_to(cx-ext.width()/2.0-ext.x_bearing(), yy); let _=cr.show_text(txt);
    }
}
