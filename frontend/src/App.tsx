import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppProvider } from "./context/AppContext";
import { Layout } from "./components/Layout";
import { OverviewPage } from "./pages/OverviewPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { ForecastPage } from "./pages/ForecastPage";
import { InventoryPage } from "./pages/InventoryPage";
import { PurchasePlannerPage } from "./pages/PurchasePlannerPage";
import { SimulatorPage } from "./pages/SimulatorPage";
import { AdvisorPage } from "./pages/AdvisorPage";
import { DataManagementPage } from "./pages/DataManagementPage";

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <AppProvider>
        <Layout>
          <Routes>
            <Route path="/" element={<OverviewPage />} />
            <Route path="/analytics" element={<AnalyticsPage />} />
            <Route path="/forecast" element={<ForecastPage />} />
            <Route path="/inventory" element={<InventoryPage />} />
            <Route path="/purchase-planner" element={<PurchasePlannerPage />} />
            <Route path="/simulator" element={<SimulatorPage />} />
            <Route path="/advisor" element={<AdvisorPage />} />
            <Route path="/data" element={<DataManagementPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </AppProvider>
    </BrowserRouter>
  );
};

export default App;
