// دالي دالي — JavaScript أساسي
document.addEventListener("DOMContentLoaded", function () {
    // قائمة الهواتف (الهاتف)
    var toggle = document.querySelector(".menu-toggle");
    var nav = document.querySelector(".nav");
    if (toggle && nav) {
        toggle.setAttribute("aria-expanded", "false");
        toggle.addEventListener("click", function () {
            var open = nav.classList.toggle("open");
            toggle.setAttribute("aria-expanded", open ? "true" : "false");
        });
    }

    // إغلاق القائمة عند النقر على رابط
    var links = document.querySelectorAll(".nav-link");
    links.forEach(function (link) {
        link.addEventListener("click", function () {
            nav.classList.remove("open");
        });
    });

    // إظهار/إخفاء رمز الدخول
    var toggleBtn = document.getElementById("togglePass");
    var passInput = document.getElementById("passcode");
    if (toggleBtn && passInput) {
        toggleBtn.addEventListener("click", function () {
            var eye = toggleBtn.querySelector(".icon-eye");
            var eyeOff = toggleBtn.querySelector(".icon-eye-off");
            if (passInput.type === "password") {
                passInput.type = "text";
                eye.style.display = "none";
                eyeOff.style.display = "block";
            } else {
                passInput.type = "password";
                eye.style.display = "block";
                eyeOff.style.display = "none";
            }
        });
    }

    // تسجيل Service Worker — يجعل التطبيق قابلاً للتثبيت ويعمل بدون إنترنت للصفحات المخزّنة
    if ("serviceWorker" in navigator) {
        window.addEventListener("load", function () {
            navigator.serviceWorker.register("/sw.js").catch(function () { /* تجاهل */ });
        });
    }

    // زرّ «تثبيت التطبيق» (يظهر عندما يسمح المتصفح بذلك — الهاتف أو الحاسوب)
    var installBtn = document.getElementById("install-app");
    var deferredPrompt = null;
    window.addEventListener("beforeinstallprompt", function (e) {
        e.preventDefault();
        deferredPrompt = e;
        if (installBtn) installBtn.style.display = "inline-block";
    });
    if (installBtn) {
        installBtn.addEventListener("click", function () {
            if (!deferredPrompt) return;
            deferredPrompt.prompt();
            deferredPrompt.userChoice.then(function () {
                deferredPrompt = null;
                installBtn.style.display = "none";
            });
        });
    }
    window.addEventListener("appinstalled", function () {
        if (installBtn) installBtn.style.display = "none";
    });

    // مؤشر أثناء التوليد (قد يستغرق وقتاً مع الذكاء الاصطناعي)
    var genForm = document.getElementById("gen-form");
    var genBtn = document.getElementById("gen-btn");
    if (genForm && genBtn) {
        genForm.addEventListener("submit", function () {
            genBtn.classList.add("loading");
            genBtn.textContent = "⏳ جارٍ التوليد… قد يستغرق حتى دقيقة";
        });
    }

    // مؤشر أثناء استخراج/توليد من الملف المرفوع
    document.querySelectorAll(".upload-form").forEach(function (form) {
        form.addEventListener("submit", function () {
            var submit = form.querySelector(".submit-btn");
            if (submit) {
                submit.classList.add("loading");
                submit.textContent = "⏳ جارٍ التحليل… قد يستغرق حتى دقيقة";
            }
        });
    });

    // عرض اسم الملف عند الرفع (يدعم عدة نماذج: دليل + درس)
    document.querySelectorAll(".upload-form").forEach(function (form) {
        var input = form.querySelector(".file-input");
        var nameEl = form.querySelector(".file-name");
        var submit = form.querySelector(".submit-btn");
        var choose = form.querySelector(".choose-btn");
        if (!input) return;
        if (choose) {
            choose.addEventListener("click", function () { input.click(); });
        }
        input.addEventListener("change", function () {
            if (input.files.length > 0) {
                var f = input.files[0];
                var sizeKB = Math.round(f.size / 1024);
                if (nameEl) nameEl.textContent = "✅ " + f.name + " (" + sizeKB + " KB)";
                if (submit) submit.style.display = "block";
            } else {
                if (nameEl) nameEl.textContent = "";
                if (submit) submit.style.display = "none";
            }
        });
    });
});
