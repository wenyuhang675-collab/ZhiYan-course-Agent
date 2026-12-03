import { configureStore } from "@reduxjs/toolkit";
import { apiSlice } from "../services/apiSlice";
// digitalScriptApi 是 apiSlice.injectEndpoints(...) 的返回值，
// 与 apiSlice 是同一个对象：endpoints 已经注入到同一个 reducerPath 下，
// 因此不能再单独注册一次 reducer / middleware（否则 computed key 重复，运行时也会重复注册）。
import "../services/digitalScriptApi";
import authReducer from "../features/auth/authSlice";
import courseReducer from "../features/course/courseSlice";
import playerReducer from "../features/player/playerSlice";

export const store = configureStore({
  reducer: {
    auth: authReducer,
    course: courseReducer,
    player: playerReducer,
    [apiSlice.reducerPath]: apiSlice.reducer
  },
  middleware: (getDefaultMiddleware) => getDefaultMiddleware().concat(apiSlice.middleware)
});

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;
