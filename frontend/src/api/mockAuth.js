// Mock local : VITE_USE_MOCK=true (aucun appel réseau). À retirer quand le backend 2.1 est branché.
const wait = (ms = 500) => new Promise((r) => setTimeout(r, ms));
const fail = (code) => Object.assign(new Error(code), { code });

export async function confirmEmail(token) {
  await wait();
  if (token === "expired") throw fail("TOKEN_EXPIRED");
  if (token === "used") throw fail("TOKEN_USED");
  if (token === "invalid" || !token) throw fail("TOKEN_INVALID");
  if (token === "network") throw fail("NETWORK");
  if (token === "enseignant") return { email: "enseignant@enspd-udo.cm", profil: "enseignant" };
  return { email: "line.ngobassa@enspd-udo.cm", profil: "etudiant" };
}

export async function requestPasswordReset(email) {
  await wait();
  void email;
  return {};
}

export async function resetPassword(token, password) {
  await wait();
  if (token === "expired") throw fail("TOKEN_EXPIRED");
  if (token === "used") throw fail("TOKEN_USED");
  if (token === "invalid" || !token) throw fail("TOKEN_INVALID");
  if (token === "weak") throw fail("WEAK_PASSWORD");
  if (token === "network") throw fail("NETWORK");
  void password;
  return {};
}
