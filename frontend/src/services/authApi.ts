import { apiSlice } from "./apiSlice";
import { setCredentials, clearCredentials } from "../features/auth/authSlice";

export interface SignInRequest {
  email: string;
  password: string;
}

export interface SignUpRequest extends SignInRequest {
  nickname?: string;
}

export interface AuthResponse {
  token: string;
  user: {
    id: string;
    email: string;
    nickname?: string;
  };
}

export const authApi = apiSlice.injectEndpoints({
  endpoints: (builder) => ({
    signIn: builder.mutation<AuthResponse, SignInRequest>({
      query: (credentials) => ({
        url: "/auth/login",
        method: "POST",
        body: credentials
      }),
      async onQueryStarted(arg, { dispatch, queryFulfilled }) {
        try {
          const { data } = await queryFulfilled;
          dispatch(setCredentials(data));
        } catch {
          dispatch(clearCredentials());
        }
      }
    }),
    signUp: builder.mutation<AuthResponse, SignUpRequest>({
      query: (payload) => ({
        url: "/auth/register",
        method: "POST",
        body: payload
      }),
      async onQueryStarted(arg, { dispatch, queryFulfilled }) {
        try {
          const { data } = await queryFulfilled;
          dispatch(setCredentials(data));
        } catch {
          dispatch(clearCredentials());
        }
      }
    })
  })
});

export const { useSignInMutation, useSignUpMutation } = authApi;

