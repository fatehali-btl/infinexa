/** Who this product is. The facts stand in brand.json, which the server, the build and the installer read too. What is null is shown nowhere. */
import facts from '../../src/infinexa/brand.json';

export const BRAND: { name: string; tagline: string; publisher: string | null; website: string | null; support: string | null } = facts;
export const PRODUCT = BRAND.name;
/** What answers in the interface, whichever provider writes the text. */
export const ASSISTANT = `${PRODUCT} AI`;
