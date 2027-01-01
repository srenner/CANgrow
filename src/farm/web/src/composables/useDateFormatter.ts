import { useServerTime } from './useServerTime';

export function useDateFormatter() {
    const { formatDateTime, formatDay } = useServerTime();

    const formatDate = (d: number | null | undefined) => {
        if (d == null) return '';
        return formatDateTime(d);
    };

    const formatDayValue = (d: number | null | undefined) => {
        if (d == null) return '';
        return formatDay(d);
    };

    return {
        formatDate,
        formatDay: formatDayValue,
    };
}
