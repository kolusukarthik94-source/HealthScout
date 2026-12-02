/**
 * HealthScout Client-Side JavaScript
 * Optimized for Fast 3G Connections & Budget Android Phones
 * Features:
 * 1. Simple, plain-language Multilingual dictionary (English, Telugu, Hindi).
 * 2. 1-Tap Geolocation detection with seamless district fallback.
 * 3. Mobile drawer menu toggler.
 * 4. Theme toggler (Dark / Light) with localStorage persistence.
 * 5. Toast notification system.
 * 6. Appointment modal dialog handlers.
 */

// Simple, Everyday Multilingual Dictionary (No complex jargon)
const TRANSLATIONS = {
    en: {
        appName: "HealthScout",
        tagline: "Free Regional Hospital & Bed Status Guide",
        heroTitle: "Explore Hospital Listings and Bed Reports",
        heroSub: "Browse reported bed counts. Check the report time and confirm availability with the hospital.",
        emergencyTitle: "EMERGENCY / SOS",
        emergencyDesc: "Nearby hospitals with recent matching ICU reports. Call the hospital to confirm availability.",
        emergencyBtn: "🚨 Search Nearby ICU Reports",
        routineTitle: "FIND DOCTORS & CLINICS",
        routineDesc: "Search specialists, recorded consultation fees, and hospital listings.",
        routineBtn: "🔍 Browse Doctors & Clinics",
        nearestIcu: "Nearby Hospitals With Recent ICU Reports",
        callNow: "Call Hospital",
        getDirections: "Get Directions",
        distKm: "km away",
        etaMin: "rough travel-time estimate",
        availIcuBeds: "ICU Beds Reported Open",
        availGenBeds: "General Beds Reported Open",
        specialtiesTitle: "Tap What You Need Help With (Easy Icons):",
        allHospitals: "All Hospitals",
        heartLabel: "Heart / Chest Pain",
        boneLabel: "Bones / Joint Pain",
        eyeLabel: "Vision / Eye Care",
        childLabel: "Children & Babies",
        brainLabel: "Brain & Nerves",
        lungsLabel: "Lungs & Breathing",
        generalLabel: "Fever / General Checkup",
        emergencyCareLabel: "24x7 Emergency",
        filterPlaceholder: "Search hospital name, area or doctor (e.g. Apollo, Guntur)...",
        bookAppointment: "Request a Visit",
        adminPortal: "Hospital Admin",
        analyticsTitle: "Healthcare Capacity Analytics",
        callAmbulance: "Call 108 (Free)",
        whatsAppHelp: "WhatsApp Help",
    },
    te: {
        appName: "హెల్త్‌స్కౌట్ (HealthScout)",
        tagline: "ఉచిత ఆసుపత్రి మరియు ఖాళీ బెడ్ల వివరాలు",
        heroTitle: "ఆసుపత్రులు మరియు బెడ్ల నివేదికలు చూడండి",
        heroSub: "నమోదు చేసిన బెడ్ల వివరాలు చూడండి. నివేదిక సమయాన్ని తనిఖీ చేసి ఆసుపత్రితో అందుబాటును నిర్ధారించుకోండి.",
        emergencyTitle: "అత్యవసర చికిత్స (EMERGENCY / SOS)",
        emergencyDesc: "తాజా ICU నివేదికలు చూడండి. అందుబాటును ఆసుపత్రికి ఫోన్ చేసి నిర్ధారించుకోండి.",
        emergencyBtn: "🚨 సమీప ICU నివేదికలు వెతకండి",
        routineTitle: "వైద్యులు & సాధారణ సంరక్షణ",
        routineDesc: "వైద్యులు, నమోదు చేసిన ఫీజులు మరియు ఆసుపత్రుల వివరాలు.",
        routineBtn: "🔍 వైద్యుల వివరాలు చూడండి",
        nearestIcu: "తాజా ICU నివేదికలతో సమీప ఆసుపత్రులు",
        callNow: "ఆసుపత్రికి ఫోన్ చేయండి",
        getDirections: "రూట్ మ్యాప్ చూడండి",
        distKm: "కిలోమీటర్ల దూరం",
        etaMin: "సుమారు ప్రయాణ సమయం",
        availIcuBeds: "నివేదికలో ఖాళీ ICU బెడ్లు",
        availGenBeds: "నివేదికలో ఖాళీ జనరల్ బెడ్లు",
        specialtiesTitle: "మీ సమస్యను తాకండి (సులువైన చిహ్నాలు):",
        allHospitals: "అన్ని ఆసుపత్రులు",
        heartLabel: "గుండె / ఛాతీ నొప్పి",
        boneLabel: "ఎముకలు / కీళ్ల నొప్పి",
        eyeLabel: "కంటి సమస్యలు",
        childLabel: "చిన్న పిల్లల సంరక్షణ",
        brainLabel: "మెదడు / నరాలు",
        lungsLabel: "ఊపిరితిత్తులు / దగ్గు",
        generalLabel: "జ్వరం / సాధారణ వైద్యం",
        emergencyCareLabel: "24x7 అత్యవసరం",
        filterPlaceholder: "ఆసుపత్రి పేరు లేదా డాక్టర్‌ను వెతకండి...",
        bookAppointment: "అపాయింట్‌మెంట్ అభ్యర్థించండి",
        adminPortal: "అడ్మిన్ పోర్టల్",
        analyticsTitle: "ఆరోగ్య రంగ విశ్లేషణలు",
        callAmbulance: "108 ఉచిత అంబులెన్స్",
        whatsAppHelp: "వాట్సాప్ సహాయం",
    },
    hi: {
        appName: "हेल्थस्काउट (HealthScout)",
        tagline: "अस्पताल एवं खाली बेड की मुफ्त जानकारी",
        heroTitle: "अस्पताल और बेड की रिपोर्ट देखें",
        heroSub: "दर्ज की गई बेड की जानकारी देखें। रिपोर्ट का समय जाँचें और अस्पताल से उपलब्धता की पुष्टि करें।",
        emergencyTitle: "आपातकालीन सेवा (EMERGENCY / SOS)",
        emergencyDesc: "आसपास के अस्पतालों की हाल की आईसीयू रिपोर्ट देखें। उपलब्धता की पुष्टि के लिए अस्पताल को कॉल करें।",
        emergencyBtn: "🚨 आसपास की आईसीयू रिपोर्ट खोजें",
        routineTitle: "डॉक्टर और सामान्य जांच",
        routineDesc: "विशेषज्ञ डॉक्टर, दर्ज की गई फीस और अस्पताल की जानकारी देखें।",
        routineBtn: "🔍 डॉक्टरों की सूची देखें",
        nearestIcu: "हाल की आईसीयू रिपोर्ट वाले आसपास के अस्पताल",
        callNow: "अस्पताल को कॉल करें",
        getDirections: "दिशा देखें",
        distKm: "किमी दूर",
        etaMin: "यात्रा समय का अनुमान",
        availIcuBeds: "रिपोर्ट में खाली आईसीयू बेड",
        availGenBeds: "रिपोर्ट में खाली सामान्य बेड",
        specialtiesTitle: "अपनी समस्या चुनें (सरल आइकन):",
        allHospitals: "सभी अस्पताल",
        heartLabel: "हृदय / छाती दर्द",
        boneLabel: "हड्डी / जोड़ दर्द",
        eyeLabel: "आँखों की देखभाल",
        childLabel: "बच्चों के डॉक्टर",
        brainLabel: "मस्तिष्क / तंत्रिका",
        lungsLabel: "फेफड़े / सांस की तकलीफ",
        generalLabel: "बुखार / सामान्य जांच",
        emergencyCareLabel: "24x7 आपातकालीन",
        filterPlaceholder: "अस्पताल या डॉक्टर का नाम खोजें...",
        bookAppointment: "अपॉइंटमेंट का अनुरोध करें",
        adminPortal: "व्यवस्थापक पोर्टल",
        analyticsTitle: "स्वास्थ्य क्षमता विश्लेषण",
        callAmbulance: "108 मुफ्त एम्बुलेंस",
        whatsAppHelp: "व्हाट्सएप सहायता",
    }
};

// Preferences are optional; blocked browser storage must not disable navigation.
function readPreference(key, fallback) {
    try { return localStorage.getItem(key) || fallback; } catch (_) { return fallback; }
}
function savePreference(key, value) {
    try { localStorage.setItem(key, value); } catch (_) { /* Keep this page usable. */ }
}

// Initialize language, theme, and navigation on DOM ready
document.addEventListener("DOMContentLoaded", () => {
    try { localStorage.removeItem("healthscout_active_booking"); } catch (_) {}
    // 1. Theme Initialization
    const savedTheme = readPreference("healthscout_theme", "light");
    document.documentElement.setAttribute("data-theme", savedTheme);

    const themeToggleBtn = document.getElementById("themeToggleBtn");
    const mobileThemeBtn = document.getElementById("themeToggleMobileBtn");

    function updateThemeButtons(theme) {
        if (themeToggleBtn) {
            themeToggleBtn.innerHTML = theme === "dark"
                ? '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></svg>'
                : '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M20 15.5A9 9 0 0 1 8.5 4 9 9 0 1 0 20 15.5Z"/></svg>';
            themeToggleBtn.setAttribute('aria-label', theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme');
        }
        if (mobileThemeBtn) {
            mobileThemeBtn.textContent = theme === "dark" ? "Switch to light theme" : "Switch to dark theme";
        }
    }

    function toggleTheme() {
        const current = document.documentElement.getAttribute("data-theme") || "light";
        const next = current === "dark" ? "light" : "dark";
        document.documentElement.setAttribute("data-theme", next);
        savePreference("healthscout_theme", next);
        updateThemeButtons(next);
        showToast(next === "dark" ? "🌙 Dark theme activated" : "☀️ Light theme activated", "info");
    }

    updateThemeButtons(savedTheme);
    if (themeToggleBtn) themeToggleBtn.addEventListener("click", toggleTheme);
    if (mobileThemeBtn) mobileThemeBtn.addEventListener("click", toggleTheme);

    // 2. Language Initialization
    const savedLang = readPreference("healthscout_lang", "en");
    const langSelect = document.getElementById("languageSelect");
    if (langSelect) {
        langSelect.value = savedLang;
        applyLanguage(savedLang);
        langSelect.addEventListener("change", (e) => {
            const lang = e.target.value;
            savePreference("healthscout_lang", lang);
            applyLanguage(lang);
            document.dispatchEvent(new Event("healthscout:language"));
        });
    }

    // 3. Mobile Hamburger Toggle Listener
    const menuToggle = document.getElementById("menuToggleBtn");
    const mobileDrawer = document.getElementById("mobileDrawer");
    if (menuToggle && mobileDrawer) {
        const navbar = document.querySelector('.navbar');
        const positionDrawer = () => {
            const top = navbar ? navbar.getBoundingClientRect().bottom : 56;
            mobileDrawer.style.top = `${top}px`;
            mobileDrawer.style.maxHeight = `calc(100dvh - ${top + 65}px)`;
            mobileDrawer.style.overflowY = 'auto';
        };
        if (navbar && window.ResizeObserver) new ResizeObserver(positionDrawer).observe(navbar);
        const closeDrawer = (restoreFocus = false) => {
            mobileDrawer.classList.remove('active');
            menuToggle.setAttribute('aria-expanded', 'false');
            if (restoreFocus) menuToggle.focus();
        };
        window.addEventListener('resize', () => {
            positionDrawer();
            if (!menuToggle.getClientRects().length) closeDrawer(mobileDrawer.contains(document.activeElement));
        });
        menuToggle.addEventListener("click", () => {
            positionDrawer();
            const open = !mobileDrawer.classList.contains('active');
            mobileDrawer.classList.toggle('active', open);
            menuToggle.setAttribute('aria-expanded', String(open));
            if (open) mobileDrawer.querySelector('a')?.focus();
        });
        document.addEventListener('keydown', event => {
            if (event.key === 'Escape' && mobileDrawer.classList.contains('active')) {
                event.preventDefault(); closeDrawer(true);
            }
        });
        document.addEventListener('click', event => {
            if (!mobileDrawer.contains(event.target) && !menuToggle.contains(event.target)) closeDrawer();
        });
        document.addEventListener('focusin', event => {
            if (!mobileDrawer.contains(event.target) && !menuToggle.contains(event.target)) closeDrawer();
        });
    }

    document.dispatchEvent(new Event("healthscout:language"));

    // 4. Active Booking Bar Initialization
    if (window.initActiveBookingBar) {
        window.initActiveBookingBar();
    }
});

// Apply Language to all elements with data-i18n
function applyLanguage(lang) {
    const dict = TRANSLATIONS[lang] || TRANSLATIONS.en;
    document.documentElement.lang = TRANSLATIONS[lang] ? lang : "en";
    document.querySelectorAll("[data-i18n]").forEach(elem => {
        const key = elem.getAttribute("data-i18n");
        if (dict[key]) {
            elem.textContent = dict[key];
        }
    });

    document.querySelectorAll("[data-i18n-placeholder]").forEach(elem => {
        const key = elem.getAttribute("data-i18n-placeholder");
        if (dict[key]) {
            elem.setAttribute("placeholder", dict[key]);
        }
    });
}

document.addEventListener("healthscout:availability", () => applyLanguage(document.documentElement.lang));

// Modal Dialog Controllers for Outpatient Appointments
function openAppointmentModal(hospitalId, hospitalName, doctorId, doctorName, specialty, fee) {
    const modal = document.getElementById("appointmentModal");
    if (!modal) return;
    
    document.getElementById("modalHospitalId").value = hospitalId;
    document.getElementById("modalDoctorId").value = doctorId;
    document.getElementById("modalHospName").textContent = hospitalName;
    document.getElementById("modalDocName").textContent = `${doctorName} (${specialty}) - Consultation Fee: ₹${fee}`;
    
    // Default appointment date to tomorrow
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    const localDate = `${tomorrow.getFullYear()}-${String(tomorrow.getMonth()+1).padStart(2,"0")}-${String(tomorrow.getDate()).padStart(2,"0")}`;
    const dateInput = document.getElementById("modalDate");
    const today = new Date();
    dateInput.min = `${today.getFullYear()}-${String(today.getMonth()+1).padStart(2,"0")}-${String(today.getDate()).padStart(2,"0")}`;
    dateInput.value = localDate;
    
    modal.classList.add("active");
    if (window.loadAppointmentSlots) window.loadAppointmentSlots();
}

function closeAppointmentModal() {
    const modal = document.getElementById("appointmentModal");
    if (modal && !modal.querySelector("form")?.dataset.busy) modal.classList.remove("active");
}

// Global Toast System
function showToast(message, type = "info") {
    let container = document.getElementById("toastContainer");
    if (!container) {
        container = document.createElement("div");
        container.id = "toastContainer";
        container.className = "toast-container";
        container.setAttribute("role", "status");
        container.setAttribute("aria-live", "polite");
        document.body.appendChild(container);
    }
    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    const icon = type === "success" ? "✓" : type === "error" ? "⚠️" : "ℹ️";
    toast.textContent = `${icon} ${message}`;
    container.appendChild(toast);
    setTimeout(() => {
        toast.style.opacity = "0";
        toast.style.transition = "opacity 0.25s ease";
        setTimeout(() => toast.remove(), 250);
    }, 3500);
}

// Directory dictation shares MediMitra's bounded speech lifecycle.
// Recognition never submits a form: users must check the words and press Search.
let directorySpeech = null;
function startVoiceSearch() {
    if (directorySpeech?.isListening()) { directorySpeech.stop(); return; }
    if (!window.ScoutSpeech || !window.ScoutGuide) {
        showToast("Voice is still loading. Please type or try again.", "info"); return;
    }
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition || !window.isSecureContext) {
        showToast("Voice input is unavailable here. Please type to search.", "info"); return;
    }
    const notice = document.getElementById("directory-voice-notice");
    if (!notice || typeof notice.showModal !== "function") return;
    if (!notice.dataset.ready) {
        notice.dataset.ready = "true";
        document.getElementById("directory-voice-allow").addEventListener("click", () => { notice.close(); beginDirectoryVoice(); });
        document.getElementById("directory-voice-cancel").addEventListener("click", () => notice.close());
    }
    notice.showModal();
}
function beginDirectoryVoice() {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const micBtn = document.getElementById("voiceSearchBtn");
    if (!directorySpeech) {
        directorySpeech = ScoutSpeech.create({Recognition, secure:window.isSecureContext,
            onState: state => {
                const active = state === "starting" || state === "listening";
                micBtn?.classList.toggle("listening", active);
                micBtn?.setAttribute("aria-pressed", String(active));
                if (state === "listening") showToast("Listening… Say a hospital, specialty or city.", "info");
            },
            onText: text => {
                const searchInput = micBtn?.form?.querySelector('input[name="q"]') || document.querySelector('input[name="q"]');
                if (ScoutGuide.isSensitive(text)) {
                    if (searchInput) searchInput.value = "";
                    showToast("Please use only a hospital, specialty or city. Keep personal details out.", "info"); return;
                }
                if (searchInput) {
                    searchInput.value = text;
                    searchInput.focus();
                    showToast("Check the words in the search bar, then press Search.", "info");
                }
            },
            onError: () => showToast("Voice could not be recognised. Please try again or type.", "info")
        });
        window.addEventListener("pagehide", () => directorySpeech.stop());
        document.addEventListener("visibilitychange", () => { if (document.hidden) directorySpeech.stop(); });
    }
    const lang = readPreference("healthscout_lang", "en");
    directorySpeech.start(({te:"te-IN",hi:"hi-IN"})[lang] || "en-IN");
}

// =========================================================================
// Authorized active booking display
// =========================================================================

window.initActiveBookingBar = function() {
    const bar = document.getElementById("activeBookingBar");
    if (!bar) return;

    // Remove historical patient data saved by older versions. Always consult the
    // authorized server session, never a shared browser's cached patient record.
    try { localStorage.removeItem("healthscout_active_booking"); } catch (_) {}
    bar.style.display = "none";
    if (document.body.dataset.authenticated !== "true") return;
    fetch("/api/v1/appointments/latest", {credentials: "same-origin", cache: "no-store"})
        .then(res => res.ok ? res.json() : {active: false})
        .then(data => {
            if (!data || !data.active) return;
            renderBookingBar({
                id: data.id, hospital: data.hospital_name, doctor: data.doctor_name,
                date: data.date, slot: data.time_slot, slip_url: data.slip_url,
                whatsapp_url: data.whatsapp_url
            });
        })
        .catch(() => { bar.style.display = "none"; });
};

function renderBookingBar(booking) {
    const bar = document.getElementById("activeBookingBar");
    if (!bar || !booking) return;

    const tokenElem = document.getElementById("activeBarToken");
    const docElem = document.getElementById("activeBarDoctor");
    const hospElem = document.getElementById("activeBarHospital");
    const schedElem = document.getElementById("activeBarSchedule");
    const slipLink = document.getElementById("activeBarSlipLink");
    const waLink = document.getElementById("activeBarWaLink");
    const dismissBtn = document.getElementById("activeBarDismissBtn");

    if (tokenElem) tokenElem.textContent = `Token #${booking.id}`;
    if (docElem) docElem.textContent = booking.doctor || "Consultation";
    if (hospElem) hospElem.textContent = booking.hospital ? `• ${booking.hospital}` : "";
    if (schedElem) schedElem.textContent = booking.date ? `• 📅 ${booking.date} (${booking.slot || ''})` : "";
    if (slipLink) slipLink.href = booking.slip_url || `/appointments/${booking.id}/slip`;
    if (waLink) {
        if (booking.whatsapp_url) {
            waLink.href = booking.whatsapp_url;
            waLink.style.display = "inline-flex";
        } else {
            waLink.style.display = "none";
        }
    }

    if (dismissBtn) {
        dismissBtn.onclick = () => {
            bar.style.display = "none";

        };
    }

    bar.style.display = "block";
}




// Values stay in HTML data attributes; quoted names never become executable code.
document.addEventListener("click", (event) => {
    const book = event.target.closest("[data-book-appointment]");
    if (book) {
        if (document.body.dataset.authenticated !== "true") {
            window.location.assign("/login");
            return;
        }
        const d = book.dataset;
        openAppointmentModal(Number(d.hospitalId), d.hospitalName, Number(d.doctorId), d.doctorName, d.specialty, Number(d.fee));
    }
    const specialty = event.target.closest("[data-filter-specialty]");
    if (specialty && typeof filterDoctorsBySpec === "function") {
        filterDoctorsBySpec(specialty.dataset.filterSpecialty, specialty);
    }
});

// A restored back/forward snapshot must re-check the current account before
// showing private content from a previous login.
window.addEventListener("pageshow", event => {
    if (event.persisted && document.body.dataset.authenticated === "true") {
        window.location.reload();
    }
});

// An explicit district choice replaces a previous GPS origin. Equipment-only
// submissions continue to use the current origin.
function clearEmergencyCoordinates(form) {
    form.querySelectorAll('input[name="lat"], input[name="lon"], input[name="accuracy"]').forEach(input => input.remove());
}
