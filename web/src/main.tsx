import '@mantine/core/styles.css';
import '@mantine/notifications/styles.css';
import './styles/global.css';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { MantineProvider } from '@mantine/core';
import { Notifications } from '@mantine/notifications';
import { QueryClientProvider } from '@tanstack/react-query';
import { queryClient } from './api/queries';
import { cssVariables, theme } from './theme';
import { App } from './App';
import { SHOWN } from './ui/notify';
import notices from './ui/notices.module.css';
import { AccessGate } from './features/access/AccessGate';
import './features/notify/device';  // the service worker, installing, a notification's place

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <MantineProvider theme={theme} defaultColorScheme="dark" forceColorScheme="dark" cssVariablesResolver={cssVariables}>
      <QueryClientProvider client={queryClient}>
        <Notifications position="bottom-center" limit={SHOWN} classNames={{ root: notices.root }} />
        <AccessGate><App /></AccessGate>
      </QueryClientProvider>
    </MantineProvider>
  </StrictMode>,
);
