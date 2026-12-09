import { ref } from 'vue';

function applyTheme(dark: boolean) {
    const root = document.documentElement;
    root.classList.toggle('dark', dark);
    // Keep DaisyUI's theme in sync with the app's own `.dark` class.
    root.setAttribute('data-theme', dark ? 'dark' : 'light');
}

function initialTheme(): boolean {
    const savedTheme = localStorage.getItem('theme');
    if (savedTheme) return savedTheme === 'dark';
    return window.matchMedia('(prefers-color-scheme: dark)').matches;
}

// Shared singleton, initialized once when this module loads.
const isDark = ref(initialTheme());
applyTheme(isDark.value);

export function useDarkMode() {
    const toggleDark = () => {
        isDark.value = !isDark.value;
        applyTheme(isDark.value);
        localStorage.setItem('theme', isDark.value ? 'dark' : 'light');
    };

    return { isDark, toggleDark };
}
