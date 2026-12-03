import { createSlice, PayloadAction } from "@reduxjs/toolkit";

export interface AuthState {
  token: string | null;
  user?: {
    id: string;
    email: string;
    nickname?: string;
  };
  isAuthenticated: boolean;
}

const AUTH_STORAGE_KEY = "digital-human-auth";

const defaultState: AuthState = {
  token: null,
  user: undefined,
  isAuthenticated: false
};

const loadInitialState = (): AuthState => {
  if (typeof window === "undefined") {
    return defaultState;
  }
  try {
    const raw = window.localStorage.getItem(AUTH_STORAGE_KEY);
    if (!raw) {
      return defaultState;
    }
    const parsed = JSON.parse(raw) as Partial<AuthState>;
    if (parsed?.token) {
      return {
        token: parsed.token,
        user: parsed.user,
        isAuthenticated: true
      };
    }
    return defaultState;
  } catch {
    return defaultState;
  }
};

const persistState = (state: AuthState) => {
  if (typeof window === "undefined") {
    return;
  }
  try {
    if (state.token) {
      window.localStorage.setItem(
        AUTH_STORAGE_KEY,
        JSON.stringify({
          token: state.token,
          user: state.user
        })
      );
    } else {
      window.localStorage.removeItem(AUTH_STORAGE_KEY);
    }
  } catch {
    // 忽略本地存储异常，避免影响核心流程
  }
};

const initialState: AuthState = loadInitialState();

const authSlice = createSlice({
  name: "auth",
  initialState,
  reducers: {
    setCredentials(
      state,
      action: PayloadAction<{ token: string; user: AuthState["user"] }>
    ) {
      state.token = action.payload.token;
      state.user = action.payload.user;
      state.isAuthenticated = true;
      persistState(state);
    },
    clearCredentials(state) {
      state.token = null;
      state.user = undefined;
      state.isAuthenticated = false;
      persistState(state);
    }
  }
});

export const { setCredentials, clearCredentials } = authSlice.actions;
export default authSlice.reducer;

