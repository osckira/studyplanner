/* ==========================================================
   Study Planner - Validasi Real-Time Halaman Autentikasi
   ========================================================== */

(function () {
    'use strict';

    const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

    function isValidPhone(val) {
        const cleaned = val.replace(/[\s\-()]+/g, '');
        return /^(\+62|62|0)\d{8,13}$/.test(cleaned);
    }

    function setFieldError(input, errorEl, message) {
        if (!input || !errorEl) return;
        if (message) {
            errorEl.textContent = message;
            errorEl.classList.remove('hidden');
            input.classList.add('border-rose-400', 'focus:ring-rose-500');
            input.classList.remove('border-slate-300', 'focus:ring-indigo-500');
        } else {
            errorEl.textContent = '';
            errorEl.classList.add('hidden');
            input.classList.remove('border-rose-400', 'focus:ring-rose-500');
            input.classList.add('border-slate-300', 'focus:ring-indigo-500');
        }
    }

    function triggerShake(el) {
        if (!el) return;
        el.classList.remove('shake-error');
        void el.offsetWidth;
        el.classList.add('shake-error');
    }

    function toggleSubmitStyle(btn, enabled) {
        if (!btn) return;
        btn.disabled = !enabled;
        if (enabled) {
            btn.classList.remove('bg-slate-200', 'text-slate-400', 'cursor-not-allowed');
            btn.classList.add('bg-indigo-600', 'hover:bg-indigo-700', 'text-white', 'shadow-sm', 'cursor-pointer');
        } else {
            btn.classList.add('bg-slate-200', 'text-slate-400', 'cursor-not-allowed');
            btn.classList.remove('bg-indigo-600', 'hover:bg-indigo-700', 'text-white', 'shadow-sm', 'cursor-pointer');
        }
    }

    // --- Toggle Ikon Mata Password ---
    document.addEventListener('click', (e) => {
        const toggleBtn = e.target.closest('[data-toggle-password]');
        if (!toggleBtn) return;
        const targetId = toggleBtn.getAttribute('data-toggle-password');
        const input = document.getElementById(targetId);
        if (!input) return;

        const isHidden = input.type === 'password';
        input.type = isHidden ? 'text' : 'password';
        toggleBtn.setAttribute('aria-label', isHidden ? 'Sembunyikan password' : 'Tampilkan password');
        toggleBtn.innerHTML = `<i data-lucide="${isHidden ? 'eye-off' : 'eye'}" class="w-4 h-4"></i>`;
        if (window.lucide) window.lucide.createIcons();
    });

    // --- Indikator Kekuatan Password ---
    function evaluatePasswordStrength(pw) {
        let score = 0;
        if (pw.length >= 8) score++;
        if (/[a-z]/.test(pw) && /[A-Z]/.test(pw)) score++;
        if (/\d/.test(pw)) score++;
        if (/[^A-Za-z0-9]/.test(pw) || pw.length >= 12) score++;
        return score; // 0..4
    }

    function updateStrengthMeter(pw) {
        const container = document.getElementById('password-strength-box');
        if (!container) return;
        const bars = container.querySelectorAll('[data-strength-bar]');
        const label = document.getElementById('password-strength-label');

        if (!pw) {
            bars.forEach((b) => { b.className = 'h-1.5 flex-1 rounded-full bg-slate-200 transition-colors duration-300'; });
            if (label) {
                label.textContent = 'Minimal 8 karakter dengan kombinasi huruf & angka';
                label.className = 'text-[11px] text-slate-400 mt-1';
            }
            return;
        }

        const score = evaluatePasswordStrength(pw);
        const configs = [
            { text: 'Terlalu Lemah', bar: 'bg-rose-500', textCls: 'text-rose-600' },
            { text: 'Lemah', bar: 'bg-rose-500', textCls: 'text-rose-600' },
            { text: 'Cukup', bar: 'bg-amber-500', textCls: 'text-amber-600' },
            { text: 'Kuat', bar: 'bg-indigo-600', textCls: 'text-indigo-600' },
            { text: 'Sangat Kuat', bar: 'bg-emerald-500', textCls: 'text-emerald-600' },
        ];
        const cfg = configs[score];
        bars.forEach((b, idx) => {
            b.className = `h-1.5 flex-1 rounded-full transition-colors duration-300 ${idx < Math.max(1, score) ? cfg.bar : 'bg-slate-200'}`;
        });
        if (label) {
            label.textContent = `Kekuatan password: ${cfg.text}`;
            label.className = `text-[11px] font-medium mt-1 ${cfg.textCls}`;
        }
    }

    document.addEventListener('DOMContentLoaded', () => {
        // --- 1. Form Login ---
        const loginForm = document.getElementById('login-form');
        if (loginForm) {
            const identInput = document.getElementById('login-identifier');
            const pwInput = document.getElementById('login-password');
            const identErr = document.getElementById('login-identifier-error');
            const pwErr = document.getElementById('login-password-error');
            const submitBtn = document.getElementById('login-submit-btn');

            let identTouched = false;
            let pwTouched = false;

            function validateIdentifier(showMsg) {
                const v = identInput.value.trim();
                if (!v) {
                    if (showMsg) setFieldError(identInput, identErr, 'Email atau nomor HP wajib diisi.');
                    return false;
                }
                if (v.includes('@')) {
                    if (!EMAIL_RE.test(v)) {
                        if (showMsg) setFieldError(identInput, identErr, 'Format email belum valid (contoh: nama@email.com).');
                        return false;
                    }
                } else if (!isValidPhone(v)) {
                    if (showMsg) setFieldError(identInput, identErr, 'Masukkan email yang valid atau nomor HP (contoh: 081234567890).');
                    return false;
                }
                setFieldError(identInput, identErr, '');
                return true;
            }

            function validatePassword(showMsg) {
                const v = pwInput.value;
                if (!v) {
                    if (showMsg) setFieldError(pwInput, pwErr, 'Password wajib diisi.');
                    return false;
                }
                setFieldError(pwInput, pwErr, '');
                return true;
            }

            function syncLoginButton() {
                const bothFilled = identInput.value.trim().length > 0 && pwInput.value.length > 0;
                toggleSubmitStyle(submitBtn, bothFilled);
            }

            identInput.addEventListener('input', () => {
                if (identTouched) validateIdentifier(true);
                syncLoginButton();
            });
            identInput.addEventListener('change', syncLoginButton);
            identInput.addEventListener('blur', () => {
                identTouched = true;
                validateIdentifier(true);
            });

            pwInput.addEventListener('input', () => {
                if (pwTouched) validatePassword(true);
                syncLoginButton();
            });
            pwInput.addEventListener('change', syncLoginButton);
            pwInput.addEventListener('blur', () => {
                pwTouched = true;
                validatePassword(true);
            });

            // Cek ulang untuk browser autofill
            syncLoginButton();
            setTimeout(syncLoginButton, 250);
            setTimeout(syncLoginButton, 800);

            loginForm.addEventListener('submit', (e) => {
                identTouched = true;
                pwTouched = true;
                const okIdent = validateIdentifier(true);
                const okPw = validatePassword(true);
                if (!okIdent || !okPw) {
                    e.preventDefault();
                    if (!okIdent) triggerShake(identInput);
                    if (!okPw) triggerShake(pwInput);
                    return;
                }
                if (window.setButtonLoading) {
                    window.setButtonLoading(submitBtn, true, 'Sedang masuk...');
                }
            });
        }

        // --- 2. Form Daftar ---
        const regForm = document.getElementById('register-form');
        if (regForm) {
            const namaInput = document.getElementById('reg-nama');
            const emailInput = document.getElementById('reg-email');
            const phoneInput = document.getElementById('reg-phone');
            const pwInput = document.getElementById('reg-password');
            const confirmInput = document.getElementById('reg-confirm');
            const submitBtn = document.getElementById('register-submit-btn');

            const errs = {
                nama: document.getElementById('reg-nama-error'),
                email: document.getElementById('reg-email-error'),
                phone: document.getElementById('reg-phone-error'),
                pw: document.getElementById('reg-password-error'),
                confirm: document.getElementById('reg-confirm-error'),
            };
            const touched = { nama: false, email: false, phone: false, pw: false, confirm: false };

            function validateAll(forceShow) {
                let ok = true;
                const namaVal = namaInput.value.trim();
                if (namaVal.length < 2) {
                    if (forceShow || touched.nama) setFieldError(namaInput, errs.nama, 'Nama minimal 2 karakter.');
                    ok = false;
                } else {
                    setFieldError(namaInput, errs.nama, '');
                }

                const emailVal = emailInput.value.trim();
                if (!EMAIL_RE.test(emailVal)) {
                    if (forceShow || touched.email) setFieldError(emailInput, errs.email, 'Format email belum valid.');
                    ok = false;
                } else {
                    setFieldError(emailInput, errs.email, '');
                }

                const phoneVal = phoneInput.value.trim();
                if (phoneVal && !isValidPhone(phoneVal)) {
                    if (forceShow || touched.phone) setFieldError(phoneInput, errs.phone, 'Nomor HP tidak valid (contoh: 081234567890).');
                    ok = false;
                } else {
                    setFieldError(phoneInput, errs.phone, '');
                }

                const pwVal = pwInput.value;
                updateStrengthMeter(pwVal);
                if (pwVal.length < 8 || !/[A-Za-z]/.test(pwVal) || !/\d/.test(pwVal)) {
                    if (forceShow || touched.pw) setFieldError(pwInput, errs.pw, 'Minimal 8 karakter serta mengandung huruf & angka.');
                    ok = false;
                } else {
                    setFieldError(pwInput, errs.pw, '');
                }

                const confVal = confirmInput.value;
                if (!confVal || confVal !== pwVal) {
                    if (forceShow || touched.confirm) setFieldError(confirmInput, errs.confirm, 'Konfirmasi password tidak cocok.');
                    ok = false;
                } else {
                    setFieldError(confirmInput, errs.confirm, '');
                }

                const filledRequired = namaVal && emailVal && pwVal && confVal;
                toggleSubmitStyle(submitBtn, Boolean(filledRequired));
                return ok;
            }

            [
                [namaInput, 'nama'],
                [emailInput, 'email'],
                [phoneInput, 'phone'],
                [pwInput, 'pw'],
                [confirmInput, 'confirm'],
            ].forEach(([el, key]) => {
                if (!el) return;
                el.addEventListener('input', () => validateAll(false));
                el.addEventListener('blur', () => {
                    touched[key] = true;
                    validateAll(false);
                });
            });

            validateAll(false);

            regForm.addEventListener('submit', (e) => {
                if (!validateAll(true)) {
                    e.preventDefault();
                    triggerShake(regForm);
                    return;
                }
                if (window.setButtonLoading) {
                    window.setButtonLoading(submitBtn, true, 'Mendaftarkan akun...');
                }
            });
        }

        // --- 3. Form Reset Password ---
        const resetForm = document.getElementById('reset-form');
        if (resetForm) {
            const pwInput = document.getElementById('reset-password');
            const confirmInput = document.getElementById('reset-confirm');
            const pwErr = document.getElementById('reset-password-error');
            const confErr = document.getElementById('reset-confirm-error');
            const submitBtn = document.getElementById('reset-submit-btn');

            function validateReset(forceShow) {
                let ok = true;
                const pwVal = pwInput.value;
                updateStrengthMeter(pwVal);
                if (pwVal.length < 8 || !/[A-Za-z]/.test(pwVal) || !/\d/.test(pwVal)) {
                    if (forceShow) setFieldError(pwInput, pwErr, 'Minimal 8 karakter serta mengandung huruf & angka.');
                    ok = false;
                } else {
                    setFieldError(pwInput, pwErr, '');
                }
                if (confirmInput.value !== pwVal || !confirmInput.value) {
                    if (forceShow) setFieldError(confirmInput, confErr, 'Konfirmasi password tidak cocok.');
                    ok = false;
                } else {
                    setFieldError(confirmInput, confErr, '');
                }
                toggleSubmitStyle(submitBtn, Boolean(pwVal && confirmInput.value));
                return ok;
            }

            pwInput.addEventListener('input', () => validateReset(false));
            confirmInput.addEventListener('input', () => validateReset(false));
            validateReset(false);

            resetForm.addEventListener('submit', (e) => {
                if (!validateReset(true)) {
                    e.preventDefault();
                    triggerShake(resetForm);
                    return;
                }
                if (window.setButtonLoading) {
                    window.setButtonLoading(submitBtn, true, 'Menyimpan password...');
                }
            });
        }
    });
})();
