import {
  CognitoUserPool,
  CognitoUser,
  AuthenticationDetails,
} from 'amazon-cognito-identity-js';
import { config } from './config';

const pool = new CognitoUserPool({
  UserPoolId: config.userPoolId || 'ap-southeast-2_placeholder',
  ClientId: config.clientId || 'placeholder',
});

let pendingUser = null; // user đang ở bước NEW_PASSWORD_REQUIRED

const MOCK_KEY = 'mockUser';

export function login(username, password) {
  if (config.useMock) { localStorage.setItem(MOCK_KEY, username || 'demo'); return Promise.resolve({ status: 'OK' }); }
  return new Promise((resolve, reject) => {
    const user = new CognitoUser({ Username: username, Pool: pool });
    user.authenticateUser(new AuthenticationDetails({ Username: username, Password: password }), {
      onSuccess: (session) => resolve({ status: 'OK', session }),
      onFailure: reject,
      // Tài khoản admin do M1 tạo trong Cognito lần đầu phải đổi mật khẩu
      newPasswordRequired: () => {
        pendingUser = user;
        resolve({ status: 'NEW_PASSWORD_REQUIRED' });
      },
    });
  });
}

export function completeNewPassword(newPassword) {
  return new Promise((resolve, reject) => {
    if (!pendingUser) return reject(new Error('Phiên đăng nhập đã hết, hãy đăng nhập lại.'));
    pendingUser.completeNewPasswordChallenge(newPassword, {}, {
      onSuccess: (session) => { pendingUser = null; resolve(session); },
      onFailure: reject,
    });
  });
}

export function logout() {
  if (config.useMock) { localStorage.removeItem(MOCK_KEY); return; }
  const u = pool.getCurrentUser();
  if (u) u.signOut();
}

/** Trả về ID token (JWT) còn hạn; tự refresh nếu cần. null nếu chưa đăng nhập. */
export function getIdToken() {
  if (config.useMock) return Promise.resolve(localStorage.getItem(MOCK_KEY) ? 'mock-token' : null);
  return new Promise((resolve) => {
    const u = pool.getCurrentUser();
    if (!u) return resolve(null);
    u.getSession((err, session) => {
      if (err || !session || !session.isValid()) return resolve(null);
      resolve(session.getIdToken().getJwtToken());
    });
  });
}

export function currentUsername() {
  if (config.useMock) return `${localStorage.getItem(MOCK_KEY)} (mock)`;
  const u = pool.getCurrentUser();
  return u ? u.getUsername() : null;
}
