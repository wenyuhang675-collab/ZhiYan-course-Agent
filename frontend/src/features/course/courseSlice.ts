import { createSlice, PayloadAction } from "@reduxjs/toolkit";

export interface CourseSummary {
  id: string;
  title: string;
  coverUrl: string;
  category: string;
  level: string;
  description: string;
}

export interface CourseState {
  courses: CourseSummary[];
  categories: string[];
  loading: boolean;
}

const initialState: CourseState = {
  courses: [],
  categories: [],
  loading: false
};

const courseSlice = createSlice({
  name: "course",
  initialState,
  reducers: {
    setCourses(state, action: PayloadAction<CourseSummary[]>) {
      state.courses = action.payload;
    },
    setCategories(state, action: PayloadAction<string[]>) {
      state.categories = action.payload;
    },
    setLoading(state, action: PayloadAction<boolean>) {
      state.loading = action.payload;
    }
  }
});

export const { setCourses, setCategories, setLoading } = courseSlice.actions;
export default courseSlice.reducer;

