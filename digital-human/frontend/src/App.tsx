import { Navigate, Route, Routes } from "react-router-dom";
import { useAppSelector } from "./store/hooks";
import MainLayout from "./layouts/MainLayout";
import HomePage from "./pages/HomePage";
import CourseListPage from "./pages/CourseListPage";
import CourseDetailPage from "./pages/CourseDetailPage";
import LearningCenterPage from "./pages/LearningCenterPage";
import AssistantPage from "./pages/AssistantPage";
import MyVideosPage from "./pages/MyVideosPage";
import PlayerPage from "./pages/PlayerPage";
import SignInPage from "./pages/SignInPage";
import SignUpPage from "./pages/SignUpPage";

const App = () => {
  const { isAuthenticated } = useAppSelector((state) => state.auth);

  return (
    <Routes>
      <Route path="/" element={<MainLayout />}>
        <Route index element={<HomePage />} />
        <Route path="courses" element={<CourseListPage />} />
        <Route path="courses/:courseId" element={<CourseDetailPage />} />
        <Route
          path="learning"
          element={isAuthenticated ? <LearningCenterPage /> : <Navigate to="/signin" />}
        />
        <Route
          path="player/:courseId"
          element={isAuthenticated ? <PlayerPage /> : <Navigate to="/signin" />}
        />
        <Route path="assistant" element={<AssistantPage />} />
        <Route path="my-videos" element={<MyVideosPage />} />
        <Route path="signin" element={<SignInPage />} />
        <Route path="signup" element={<SignUpPage />} />
      </Route>
    </Routes>
  );
};

export default App;

