import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import './index.css';
import App from './App.tsx';
import { I18nProvider } from './lib/i18n.tsx';
import { WorkspaceProvider } from './lib/workspace.tsx';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <WorkspaceProvider>
      <I18nProvider>
        <App />
      </I18nProvider>
    </WorkspaceProvider>
  </StrictMode>,
);
