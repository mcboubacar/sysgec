import { useSyncExternalStore } from "react";

// L’édition ne doit commencer qu’une fois les gestionnaires de saisie et
// de récupération de session attachés au formulaire rendu par le serveur.
const subscribe = () => () => {};
export function useFormReady() {
  return useSyncExternalStore(subscribe, () => true, () => false);
}
