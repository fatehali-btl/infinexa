import { createContext, useContext } from 'react';

export const Dark = createContext(false);
export const useDark = () => useContext(Dark);
