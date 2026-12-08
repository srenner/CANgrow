import { useServerTime } from './useServerTime';

export function useDateFormatter() {
    const { formatDateTime } = useServerTime();

    const formatDate = (d: number | null | undefined) => {
        if (d == null) return '';
        return formatDateTime(d);
    };

    return { formatDate };
}
