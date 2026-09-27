import { BrowserRouter, Routes, Route } from "react-router-dom";

import EvaluationPage from "./pages/EvaluationPage";
import HowItWorksPage from "./pages/HowItWorksPage";
import AboutPage from "./pages/AboutPage";

function App() {
  return (
    <BrowserRouter>
      <Routes>

        <Route
          path="/"
          element={<EvaluationPage />}
        />

        <Route
          path="/how-it-works"
          element={<HowItWorksPage />}
        />

        <Route
          path="/about"
          element={<AboutPage />}
        />

      </Routes>
    </BrowserRouter>
  );
}

export default App;