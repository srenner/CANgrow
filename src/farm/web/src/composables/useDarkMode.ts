import { ref, onMounted } from 'vue';

function applyTheme(dark: boolean) {
    const root = document.documentElement;
    root.classList.toggle('dark', dark);
    // Keep DaisyUI's theme in sync with the app's own `.dark` class. Without
    // this, DaisyUI follows the OS preference and `base-*` colors can mismatch
    // the Tailwind light/dark text colors.
    root.setAttribute('data-theme', dark ? 'dark' : 'light');
}

export function useDarkMode() {
    const isDark = ref(false);

    const toggleDark = () => {
        isDark.value = !isDark.value;
        applyTheme(isDark.value);
        localStorage.setItem('theme', isDark.value ? 'dark' : 'light');
    };

    onMounted(() => {
        const savedTheme = localStorage.getItem('theme');
        isDark.value =
            savedTheme === 'dark' ||
            (!savedTheme && window.matchMedia('(prefers-color-scheme: dark)').matches);
        applyTheme(isDark.value);
    });

    return { isDark, toggleDark };
}
