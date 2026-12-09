/* Interaksi UI, modal, toast, ripple, dan request AJAX */

(function () {
    'use strict';

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : '';
    }

    function escapeHtml(str) {
        const div = document.createElement('div');
        div.textContent = str == null ? '' : String(str);
        return div.innerHTML;
    }

    // --- Toast Notification ---
    window.showToast = function (message, type = 'success') {
        const container = document.getElementById('toast-container');
        if (!container) return;

        const styles = {
            success: 'bg-emerald-50 text-emerald-800 border-emerald-200',
            error: 'bg-rose-50 text-rose-800 border-rose-200',
            warning: 'bg-amber-50 text-amber-800 border-amber-200',
            info: 'bg-indigo-50 text-indigo-800 border-indigo-200',
        };
        const iconNames = {
            success: 'check-circle-2',
            error: 'alert-circle',
            warning: 'alert-triangle',
            info: 'info',
        };

        const toast = document.createElement('div');
        toast.className = `toast-enter pointer-events-auto p-3.5 rounded-xl border shadow-lg flex items-center justify-between gap-3 text-sm max-w-sm w-full ${styles[type] || styles.info}`;
        toast.innerHTML = `
            <div class="flex items-center space-x-2.5 min-w-0">
                <i data-lucide="${iconNames[type] || 'info'}" class="w-4 h-4 shrink-0"></i>
                <span class="font-medium leading-snug">${escapeHtml(message)}</span>
            </div>
            <button type="button" class="text-current opacity-60 hover:opacity-100 shrink-0" aria-label="Tutup">
                <i data-lucide="x" class="w-4 h-4"></i>
            </button>
        `;
        const closeBtn = toast.querySelector('button');
        const dismiss = () => {
            toast.classList.add('toast-exit');
            setTimeout(() => toast.remove(), 260);
        };
        closeBtn.addEventListener('click', dismiss);

        container.appendChild(toast);
        if (window.lucide) window.lucide.createIcons();
        setTimeout(dismiss, 4200);
    };

    // --- Animasi Modal ---
    window.openModal = function (modalId) {
        const modal = document.getElementById(modalId);
        if (!modal) return;
        modal.classList.remove('hidden');
        // Pastikan browser membaca display:flex sebelum menambah kelas animasi
        requestAnimationFrame(() => {
            modal.classList.add('modal-open');
            const firstInput = modal.querySelector('input:not([type="hidden"]), select, textarea');
            if (firstInput) firstInput.focus();
        });
    };

    window.closeModal = function (modalId) {
        const modal = document.getElementById(modalId);
        if (!modal || modal.classList.contains('hidden')) return;
        modal.classList.remove('modal-open');
        setTimeout(() => {
            modal.classList.add('hidden');
        }, 220);
    };

    // Tutup modal saat klik backdrop atau tekan Escape
    document.addEventListener('click', (e) => {
        if (e.target.classList && e.target.classList.contains('modal-backdrop')) {
            window.closeModal(e.target.id);
        }
    });
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            document.querySelectorAll('.modal-backdrop:not(.hidden)').forEach((m) => {
                window.closeModal(m.id);
            });
        }
    });

    // --- Efek Ripple pada Tombol ---
    document.addEventListener('click', (e) => {
        const btn = e.target.closest('.btn-ripple');
        if (!btn || btn.disabled) return;
        const rect = btn.getBoundingClientRect();
        const size = Math.max(rect.width, rect.height) * 0.65;
        const ripple = document.createElement('span');
        ripple.className = 'ripple-circle';
        ripple.style.width = `${size}px`;
        ripple.style.height = `${size}px`;
        ripple.style.left = `${e.clientX - rect.left - size / 2}px`;
        ripple.style.top = `${e.clientY - rect.top - size / 2}px`;
        btn.appendChild(ripple);
        setTimeout(() => ripple.remove(), 580);
    });

    // --- Loading State pada Tombol Submit Form Biasa ---
    window.setButtonLoading = function (btn, isLoading, loadingText) {
        if (!btn) return;
        if (isLoading) {
            if (!btn.dataset.originalHtml) {
                btn.dataset.originalHtml = btn.innerHTML;
            }
            btn.disabled = true;
            const label = loadingText || btn.dataset.loadingText || 'Memproses...';
            btn.innerHTML = `
                <svg class="animate-spin h-4 w-4 shrink-0" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                    <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                    <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path>
                </svg>
                <span>${escapeHtml(label)}</span>
            `;
        } else {
            btn.disabled = false;
            if (btn.dataset.originalHtml) {
                btn.innerHTML = btn.dataset.originalHtml;
                if (window.lucide) window.lucide.createIcons();
            }
        }
    };

    document.addEventListener('submit', (e) => {
        const form = e.target;
        if (form.dataset.ajaxForm === 'true' || form.dataset.noAutoLoading === 'true') return;
        // Jika form dicegah oleh handler validasi sebelumnya
        setTimeout(() => {
            if (e.defaultPrevented) return;
            const btn = form.querySelector('button[type="submit"]');
            if (btn && !btn.disabled) {
                window.setButtonLoading(btn, true);
            }
        }, 0);
    });

    // --- Animasi Count-Up Angka & Progress Bar ---
    window.animateCountUp = function (el, targetNum, suffix = '') {
        if (!el) return;
        const startNum = parseInt(el.dataset.currentVal || el.textContent.replace(/[^\d]/g, ''), 10) || 0;
        el.dataset.currentVal = String(targetNum);
        if (startNum === targetNum) {
            el.textContent = `${targetNum}${suffix}`;
            return;
        }
        const duration = 380;
        const startTime = performance.now();
        function step(now) {
            const progress = Math.min((now - startTime) / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3);
            const current = Math.round(startNum + (targetNum - startNum) * eased);
            el.textContent = `${current}${suffix}`;
            if (progress < 1) requestAnimationFrame(step);
        }
        requestAnimationFrame(step);
    };

    window.updateDashboardStats = function (stats) {
        if (!stats) return;
        const goalCountEl = document.getElementById('stat-goal-count');
        const goalPctEl = document.getElementById('stat-goal-pct');
        const goalBarEl = document.getElementById('stat-goal-bar');
        const goalDescEl = document.getElementById('stat-goal-desc');

        if (goalCountEl) goalCountEl.textContent = `${stats.completed_goals}/${stats.total_goals}`;
        if (goalPctEl) window.animateCountUp(goalPctEl, stats.goal_progress, '%');
        if (goalBarEl) goalBarEl.style.width = `${stats.goal_progress}%`;
        if (goalDescEl) {
            if (stats.total_goals === 0) {
                goalDescEl.textContent = 'Belum ada target hari ini.';
            } else if (stats.completed_goals === stats.total_goals) {
                goalDescEl.textContent = 'Semua target harian tercapai! Mantap!';
            } else {
                goalDescEl.textContent = `Selesaikan sisa ${stats.total_goals - stats.completed_goals} target untuk hari ini.`;
            }
        }

        const taskCountEl = document.getElementById('stat-task-count');
        const taskPctEl = document.getElementById('stat-task-pct');
        const taskBarEl = document.getElementById('stat-task-bar');
        const taskDescEl = document.getElementById('stat-task-desc');

        if (taskCountEl) taskCountEl.textContent = `${stats.completed_tasks}/${stats.total_tasks}`;
        if (taskPctEl) window.animateCountUp(taskPctEl, stats.task_progress, '%');
        if (taskBarEl) taskBarEl.style.width = `${stats.task_progress}%`;
        if (taskDescEl) {
            taskDescEl.textContent = stats.total_tasks === 0
                ? 'Belum ada catatan tugas.'
                : `${stats.total_tasks - stats.completed_tasks} tugas masih berstatus belum selesai.`;
        }
    };

    // --- Helper AJAX Fetch dengan CSRF ---
    window.apiPostForm = async function (url, formData) {
        const res = await fetch(url, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCsrfToken(),
                'X-Requested-With': 'XMLHttpRequest',
                'Accept': 'application/json',
            },
            body: formData || new FormData(),
        });
        const data = await res.json().catch(() => ({ ok: false, error: 'Respon server tidak valid.' }));
        if (!res.ok || !data.ok) {
            throw new Error(data.error || 'Terjadi kesalahan saat memproses permintaan.');
        }
        return data;
    };

    // --- Handler Toggle & Hapus Tugas/Target via AJAX ---
    document.addEventListener('submit', async (e) => {
        const form = e.target;
        if (form.dataset.ajaxForm !== 'true') return;

        const actionType = form.dataset.ajaxAction;
        if (!actionType) return;
        e.preventDefault();

        const submitBtn = form.querySelector('button[type="submit"]');
        if (actionType === 'delete-task' || actionType === 'delete-goal' || actionType === 'delete-schedule') {
            const confirmMsg = form.dataset.confirm;
            if (confirmMsg && !window.confirm(confirmMsg)) {
                return;
            }
            const row = form.closest('[data-item-row]');
            if (submitBtn) submitBtn.disabled = true;
            try {
                const data = await window.apiPostForm(form.action, new FormData(form));
                if (row) {
                    row.style.maxHeight = `${row.offsetHeight}px`;
                    requestAnimationFrame(() => row.classList.add('item-removing'));
                    setTimeout(() => {
                        row.remove();
                        if (typeof window.updateTasksCountBadges === 'function') {
                            window.updateTasksCountBadges();
                        }
                    }, 280);
                }
                if (data.stats) window.updateDashboardStats(data.stats);
                window.showToast(data.message || 'Item dihapus.', 'info');
            } catch (err) {
                if (submitBtn) submitBtn.disabled = false;
                window.showToast(err.message, 'error');
            }
            return;
        }

        if (actionType === 'toggle-task' || actionType === 'toggle-goal') {
            if (submitBtn) submitBtn.disabled = true;
            try {
                const data = await window.apiPostForm(form.action, new FormData(form));
                const row = form.closest('[data-item-row]');
                const isDone = data.status === 'Selesai';

                if (row) {
                    row.dataset.status = isDone ? 'done' : 'pending';
                    const box = form.querySelector('[data-check-box]');
                    const titleEl = row.querySelector('[data-item-title]');
                    const statusBadge = row.querySelector('[data-status-badge]');

                    if (box) {
                        if (isDone) {
                            box.className = 'w-5 h-5 rounded-md bg-emerald-500 text-white flex items-center justify-center check-pop';
                            if (box.dataset.size === 'lg') {
                                box.className = 'w-6 h-6 rounded-lg bg-emerald-500 text-white flex items-center justify-center shadow-xs check-pop';
                            }
                            box.innerHTML = '<i data-lucide="check" class="w-3.5 h-3.5 stroke-[3]"></i>';
                        } else {
                            box.className = box.dataset.size === 'lg'
                                ? 'w-6 h-6 rounded-lg border-2 border-slate-300 hover:border-indigo-600 transition'
                                : 'w-5 h-5 rounded-md border-2 border-slate-300 hover:border-indigo-600 transition';
                            box.innerHTML = '';
                        }
                    }

                    if (titleEl) {
                        titleEl.classList.toggle('line-through', isDone);
                        titleEl.classList.toggle('text-slate-400', isDone);
                        titleEl.classList.toggle('text-slate-800', !isDone);
                    }

                    if (statusBadge) {
                        if (isDone) {
                            statusBadge.textContent = 'Selesai';
                            statusBadge.className = 'text-[11px] font-semibold bg-emerald-50 text-emerald-700 px-2 py-0.5 rounded-full';
                        } else {
                            statusBadge.textContent = 'Belum Selesai';
                            statusBadge.className = 'text-[11px] font-semibold bg-amber-50 text-amber-700 px-2 py-0.5 rounded-full';
                        }
                    }

                    if (actionType === 'toggle-task' && row.dataset.surface === 'dashboard') {
                        row.classList.toggle('opacity-60', isDone);
                        row.classList.toggle('bg-slate-50', isDone);
                        row.classList.toggle('bg-white', !isDone);
                    }
                    if (actionType === 'toggle-goal') {
                        row.classList.toggle('bg-slate-50/60', isDone);
                    }
                    if (window.lucide) window.lucide.createIcons();
                }

                if (data.stats) window.updateDashboardStats(data.stats);
                window.showToast(data.message || 'Status diperbarui.', 'success');
            } catch (err) {
                window.showToast(err.message, 'error');
            } finally {
                if (submitBtn) submitBtn.disabled = false;
            }
            return;
        }

        if (actionType === 'add-log') {
            window.setButtonLoading(submitBtn, true, 'Menyimpan...');
            try {
                const data = await window.apiPostForm(form.action, new FormData(form));
                window.closeModal('modal-quick-log');
                form.reset();
                window.showToast(data.message || 'Sesi belajar dicatat!', 'success');
                // Jika sedang di dashboard, reload ringan setelah jeda agar grafik mingguan terupdate
                if (window.location.pathname === '/') {
                    setTimeout(() => window.location.reload(), 650);
                }
            } catch (err) {
                window.showToast(err.message, 'error');
            } finally {
                window.setButtonLoading(submitBtn, false);
            }
        }
    });

    // Flash message auto-dismiss lembut setelah 6 detik + sticky navbar shadow + hamburger menu
    document.addEventListener('DOMContentLoaded', () => {
        document.querySelectorAll('[data-flash-alert]').forEach((el) => {
            setTimeout(() => {
                el.style.transition = 'opacity 0.35s ease';
                el.style.opacity = '0';
                setTimeout(() => el.remove(), 350);
            }, 6000);
        });

        const navbar = document.getElementById('site-navbar');
        if (navbar) {
            const syncScrollShadow = () => {
                navbar.classList.toggle('is-scrolled', window.scrollY > 4);
            };
            syncScrollShadow();
            window.addEventListener('scroll', syncScrollShadow, { passive: true });
        }

        const menuBtn = document.getElementById('mobile-menu-toggle');
        const menuPanel = document.getElementById('mobile-menu-panel');
        if (menuBtn && menuPanel) {
            menuBtn.addEventListener('click', () => {
                const isOpen = !menuPanel.classList.contains('hidden');
                menuPanel.classList.toggle('hidden', isOpen);
                menuBtn.setAttribute('aria-expanded', String(!isOpen));
                menuBtn.innerHTML = `<i data-lucide="${isOpen ? 'menu' : 'x'}" class="w-5 h-5"></i>`;
                if (window.lucide) window.lucide.createIcons();
            });
        }
    });
})();
