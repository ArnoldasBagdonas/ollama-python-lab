function transferProgress(completed, total) {
    if (!Number.isFinite(completed) || !Number.isFinite(total) || total <= 0) return '';
    const percent = Math.floor(Math.min(1, completed / total) * 100);
    const units = ['B', 'KiB', 'MiB', 'GiB'];
    const index = Math.min(units.length - 1, Math.max(0, Math.floor(Math.log2(total) / 10)));
    const unit = 1024 ** index;
    const digits = [0, 1, 1, 2][index];
    return `${percent}% (${(completed / unit).toFixed(digits)} / ${(total / unit).toFixed(digits)} ${units[index]})`;
}

module.exports = { transferProgress };
