const base = { width: 20, height: 20, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true, focusable: "false" };
export const SendIcon = () => <svg {...base}><path d="M22 2 11 13" /><path d="M22 2 15 22l-4-9-9-4 20-7z" /></svg>;
export const CheckCircleIcon = () => <svg {...base}><circle cx="12" cy="12" r="9" /><path d="m8 12 3 3 5-6" /></svg>;
export const CheckIcon = () => <svg {...base} width="16" height="16"><path d="m5 12 5 5 9-10" /></svg>;
export const ClockIcon = ({ size = 28 }) => <svg {...base} width={size} height={size}><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>;
export const ArrowLeftIcon = () => <svg {...base} width="18" height="18"><path d="M19 12H5" /><path d="m12 19-7-7 7-7" /></svg>;
export const AlertIcon = ({ size = 28 }) => <svg {...base} width={size} height={size}><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" /><path d="M12 9v4" /><path d="M12 17h.01" /></svg>;
export const EyeIcon = () => <svg {...base}><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6Z" /><circle cx="12" cy="12" r="2.5" /></svg>;
export const EyeOffIcon = () => <svg {...base}><path d="M10.7 5.1A11.5 11.5 0 0 1 12 5c6.5 0 10 7 10 7a15.6 15.6 0 0 1-3.8 4.4" /><path d="M6.2 6.2C2.7 8.2 2 12 2 12s3.5 7 10 7c1.7 0 3.2-.5 4.6-1.1" /><path d="M14.1 14.1a3 3 0 0 1-4.2-4.2" /><path d="m2 2 20 20" /></svg>;
