import { createSlice, PayloadAction } from "@reduxjs/toolkit";

export interface PlayerState {
  courseId: string | null;
  progress: number;
}

const initialState: PlayerState = {
  courseId: null,
  progress: 0
};

const playerSlice = createSlice({
  name: "player",
  initialState,
  reducers: {
    setCurrentCourse(state, action: PayloadAction<{ courseId: string }>) {
      state.courseId = action.payload.courseId;
    },
    setProgress(state, action: PayloadAction<number>) {
      state.progress = action.payload;
    },
    resetPlayer() {
      return initialState;
    }
  }
});

export const { setCurrentCourse, setProgress, resetPlayer } = playerSlice.actions;
export default playerSlice.reducer;

