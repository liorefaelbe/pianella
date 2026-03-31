export default {
    content: ["./index.html", "./src/**/*.{ts,tsx}"],
    theme: {
        extend: {
            fontFamily: {
                logo: ["Pianella Display", "Cormorant Garamond", "Georgia", "serif"],
                brand: ["Cormorant Garamond", "Georgia", "serif"],
                display: ["Space Grotesk", "Segoe UI", "sans-serif"],
                body: ["IBM Plex Sans", "Segoe UI", "sans-serif"],
            },
            boxShadow: {
                glow: "0 0 0 1px rgba(148, 163, 184, 0.08), 0 20px 60px rgba(2, 6, 23, 0.55)",
                neon: "0 0 24px rgba(96, 165, 250, 0.32)",
            },
            backgroundImage: {
                "hero-grid": "linear-gradient(rgba(148,163,184,0.08) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,0.08) 1px, transparent 1px)",
            },
            colors: {
                ink: {
                    950: "#050816",
                    900: "#0b1020",
                    800: "#121931",
                },
            },
        },
    },
    plugins: [],
};
