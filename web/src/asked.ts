/** The record that a person chose to talk about with the assistant beside the page. Only the choice of a person puts one here. */
import { createContext, useContext } from 'react';

export interface Asked { app: string; id: string; title: string }
export const AskedAbout = createContext<{ record: Asked | null; /** Opens the assistant with it. Null takes it away again. */ ask: (record: Asked | null) => void }>({ record: null, ask: () => undefined });
export const useAsked = () => useContext(AskedAbout);
