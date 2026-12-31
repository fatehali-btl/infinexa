/** Whether it is known if the last run needs the Recover question: its list and the run itself have arrived, or could not (then the server still keeps to it). */
export const known = (listed: boolean, latest: string, run: unknown, failed: boolean) => (listed || failed) && (!latest || run !== null || failed);
