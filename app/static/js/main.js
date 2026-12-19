document.addEventListener("DOMContentLoaded", () => {
    if (window.lucide) {
        window.lucide.createIcons();
    }

    // Location selector modal
    const locationModal = document.getElementById("locationModal");
    const openLocationBtn = document.getElementById("openLocationModal");
    const closeLocationBtn = document.getElementById("closeLocationModal");
    const selectedLocationEl = document.getElementById("selectedLocation");
    const customLocationForm = document.getElementById("customLocationForm");
    const customLocationInput = document.getElementById("customLocationInput");

    const savedLocation = localStorage.getItem("rivo_delivery_location");
    if (savedLocation && selectedLocationEl) {
        selectedLocationEl.textContent = savedLocation;
    }

    const setLocation = (value) => {
        if (!value) return;
        if (selectedLocationEl) selectedLocationEl.textContent = value;
        localStorage.setItem("rivo_delivery_location", value);
        if (locationModal) locationModal.hidden = true;
    };

    if (openLocationBtn && locationModal) {
        openLocationBtn.addEventListener("click", () => {
            locationModal.hidden = false;
        });
    }

    if (closeLocationBtn && locationModal) {
        closeLocationBtn.addEventListener("click", () => {
            locationModal.hidden = true;
        });
    }

    if (locationModal) {
        locationModal.addEventListener("click", (e) => {
            if (e.target === locationModal) locationModal.hidden = true;
        });
    }

    document.querySelectorAll(".city-chip").forEach((chip) => {
        chip.addEventListener("click", () => setLocation(chip.dataset.city));
    });

    if (customLocationForm && customLocationInput) {
        customLocationForm.addEventListener("submit", (e) => {
            e.preventDefault();
            const val = customLocationInput.value.trim();
            if (val) {
                setLocation(val);
                customLocationInput.value = "";
            }
        });
    }

    // Real DB/session-backed Add to Cart
    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";
    const cartCountEl = document.getElementById("cartCount");

    document.querySelectorAll(".add-to-cart-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
            const productId = btn.dataset.productId;
            if (!productId) return;
            const qtyInput = document.getElementById("qtyInput");
            const quantity = qtyInput ? parseInt(qtyInput.value || "1", 10) : 1;
            const activeChips = Array.from(document.querySelectorAll(".variant-chip.active")).map((c) => c.textContent.trim());
            const variantInfo = activeChips.length ? activeChips.join(" / ") : "Standard";

            btn.disabled = true;
            try {
                const res = await fetch("/api/cart/add", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRFToken": csrfToken,
                    },
                    body: JSON.stringify({ product_id: productId, quantity, variant_info: variantInfo }),
                });
                const data = await res.json();
                if (res.ok) {
                    if (cartCountEl) cartCountEl.textContent = String(data.count);
                    btn.textContent = "Added to Cart";
                    setTimeout(() => {
                        btn.innerHTML = '<i data-lucide="shopping-bag" class="icon-xs"></i> Add to Cart';
                        if (window.lucide) window.lucide.createIcons();
                        btn.disabled = false;
                    }, 1000);
                } else {
                    alert(data.error || "Could not add to cart");
                    btn.disabled = false;
                }
            } catch {
                btn.disabled = false;
            }
        });
    });
});

// Phase 2: Search suggestions, product gallery, zoom, and variant chips
document.addEventListener("DOMContentLoaded", () => {
    const searchInput = document.getElementById("globalSearchInput");
    const suggestionsBox = document.getElementById("searchSuggestions");
    let debounceTimer = null;

    if (searchInput && suggestionsBox) {
        searchInput.addEventListener("input", () => {
            clearTimeout(debounceTimer);
            const q = searchInput.value.trim();
            if (q.length < 2) {
                suggestionsBox.hidden = true;
                suggestionsBox.innerHTML = "";
                return;
            }
            debounceTimer = setTimeout(async () => {
                try {
                    const res = await fetch(`/api/search-suggestions?q=${encodeURIComponent(q)}`);
                    const data = await res.json();
                    if (!data.suggestions || data.suggestions.length === 0) {
                        suggestionsBox.hidden = true;
                        return;
                    }
                    suggestionsBox.innerHTML = data.suggestions
                        .map((s) => `<a href="${s.url}" class="suggestion-item"><span>${s.label}</span><span class="suggestion-type">${s.type}</span></a>`)
                        .join("");
                    suggestionsBox.hidden = false;
                } catch {
                    suggestionsBox.hidden = true;
                }
            }, 220);
        });

        document.addEventListener("click", (e) => {
            if (!searchInput.contains(e.target) && !suggestionsBox.contains(e.target)) {
                suggestionsBox.hidden = true;
            }
        });
    }

    // Product detail thumbnail switcher & image zoom
    const mainImg = document.getElementById("mainProductImage");
    const zoomContainer = document.getElementById("zoomContainer");

    document.querySelectorAll(".thumb-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            if (mainImg && btn.dataset.src) {
                mainImg.src = btn.dataset.src;
            }
            document.querySelectorAll(".thumb-btn").forEach((b) => b.classList.remove("active"));
            btn.classList.add("active");
        });
    });

    if (zoomContainer && mainImg) {
        zoomContainer.addEventListener("click", () => {
            zoomContainer.classList.toggle("zoomed");
        });
    }

    // Variant chip selection
    document.querySelectorAll(".variant-chips").forEach((group) => {
        group.querySelectorAll(".variant-chip").forEach((chip) => {
            chip.addEventListener("click", () => {
                group.querySelectorAll(".variant-chip").forEach((c) => c.classList.remove("active"));
                chip.classList.add("active");
            });
        });
    });
});

// Phase 3: Show/hide password toggle & password strength indicator
document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".toggle-password-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            const input = document.getElementById(btn.dataset.target);
            if (!input) return;
            input.type = input.type === "password" ? "text" : "password";
        });
    });

    const regPw = document.getElementById("regPassword");
    const strengthEl = document.getElementById("pwStrengthText");
    if (regPw && strengthEl) {
        regPw.addEventListener("input", () => {
            const val = regPw.value;
            let score = 0;
            if (val.length >= 8) score++;
            if (/[A-Z]/.test(val)) score++;
            if (/[a-z]/.test(val)) score++;
            if (/\d/.test(val)) score++;
            if (!val) {
                strengthEl.textContent = "";
            } else if (score <= 2) {
                strengthEl.textContent = "Weak — use 8+ chars with upper, lower & number";
                strengthEl.style.color = "#DC2626";
            } else if (score === 3) {
                strengthEl.textContent = "Medium — almost there";
                strengthEl.style.color = "#D97706";
            } else {
                strengthEl.textContent = "Strong password";
                strengthEl.style.color = "#059669";
            }
        });
    }
});

// Homepage promotional banner carousel
document.addEventListener("DOMContentLoaded", () => {
    const slides = document.querySelectorAll(".promo-slide");
    const dots = document.querySelectorAll(".carousel-dot");
    if (slides.length > 1) {
        let current = 0;
        const showSlide = (idx) => {
            slides.forEach((s, i) => s.classList.toggle("active", i === idx));
            dots.forEach((d, i) => d.classList.toggle("active", i === idx));
            current = idx;
        };
        dots.forEach((dot) => {
            dot.addEventListener("click", () => showSlide(Number(dot.dataset.slide)));
        });
        setInterval(() => showSlide((current + 1) % slides.length), 6000);
    }
});

// Profile dropdown toggle
document.addEventListener("DOMContentLoaded", () => {
    const btn = document.getElementById("profileDropdownBtn");
    const menu = document.getElementById("profileDropdownMenu");
    if (btn && menu) {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();
            const isHidden = menu.hidden;
            menu.hidden = !isHidden;
            btn.setAttribute("aria-expanded", String(isHidden));
        });
        document.addEventListener("click", (e) => {
            if (!btn.contains(e.target) && !menu.contains(e.target)) {
                menu.hidden = true;
                btn.setAttribute("aria-expanded", "false");
            }
        });
    }
});

// Phase 4: DB-backed Wishlist toggle
document.addEventListener("DOMContentLoaded", () => {
    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";

    document.querySelectorAll(".wishlist-toggle").forEach((btn) => {
        btn.addEventListener("click", async () => {
            const productId = btn.dataset.productId;
            if (!productId) return;
            try {
                const res = await fetch(`/api/wishlist/toggle/${productId}`, {
                    method: "POST",
                    headers: { "X-CSRFToken": csrfToken },
                });
                if (res.redirected) {
                    window.location.href = res.url;
                    return;
                }
                const data = await res.json();
                if (res.ok) {
                    btn.classList.toggle("active", Boolean(data.active));
                }
            } catch {
                // ignore network error
            }
        });
    });
});

// Notifications bell dropdown & 20s polling
document.addEventListener("DOMContentLoaded", () => {
    const bellBtn = document.getElementById("notifBellBtn");
    const menu = document.getElementById("notifDropdownMenu");
    const listBody = document.getElementById("notifListBody");
    const countEl = document.getElementById("notifCount");
    const markAllBtn = document.getElementById("markAllNotifBtn");
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";

    async function loadNotifications() {
        if (!bellBtn) return;
        try {
            const res = await fetch("/api/notifications");
            if (!res.ok) return;
            const data = await res.json();
            if (countEl) countEl.textContent = String(data.unread_count);
            if (listBody) {
                listBody.innerHTML = data.notifications.length
                    ? data.notifications.map((n) => `<a href="${n.link}" data-notif-id="${n.id}" data-read="${n.is_read}" class="dropdown-item cust-notif-item" style="white-space:normal; background:${n.is_read ? "#fff" : "var(--purple-50)"};"><strong>${n.title}</strong><div style="font-size:0.78rem; color:var(--gray-500);">${n.message}</div></a>`).join("")
                    : '<div style="padding:14px; text-align:center; font-size:0.85rem; color:var(--gray-500);">No notifications</div>';
                listBody.querySelectorAll(".cust-notif-item").forEach((item) => {
                    item.addEventListener("click", async (e) => {
                        if (item.dataset.read === "false") {
                            e.preventDefault();
                            item.dataset.read = "true";
                            item.style.background = "#fff";
                            if (countEl) countEl.textContent = String(Math.max(0, parseInt(countEl.textContent || "0", 10) - 1));
                            try {
                                await fetch(`/api/notifications/${item.dataset.notifId}/read`, {
                                    method: "POST",
                                    headers: { "X-CSRFToken": csrfToken },
                                });
                            } catch {}
                            window.location.href = item.href;
                        }
                    });
                });
            }
        } catch {}
    }

    if (bellBtn && menu) {
        bellBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            menu.hidden = !menu.hidden;
            if (!menu.hidden) loadNotifications();
        });
        document.addEventListener("click", (e) => {
            if (!bellBtn.contains(e.target) && !menu.contains(e.target)) menu.hidden = true;
        });
        setInterval(loadNotifications, 20000);
    }

    markAllBtn?.addEventListener("click", async () => {
        await fetch("/api/notifications/read-all", { method: "POST", headers: { "X-CSRFToken": csrfToken } });
        loadNotifications();
    });
});
