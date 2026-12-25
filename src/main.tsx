import {StrictMode} from 'react';
import {createRoot} from 'react-dom/client';
import App from './App.tsx';
import './index.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <div role="note" style={{background: '#fef3c7', color: '#78350f', padding: '8px 12px', textAlign: 'center', fontSize: 13, fontWeight: 600}}>
      Research prototype: results are estimates or placeholders, not land or legal verification.
    </div>
    <App />
  </StrictMode>,
);
