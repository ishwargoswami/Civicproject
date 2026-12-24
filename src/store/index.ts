import { configureStore } from '@reduxjs/toolkit';
import { useDispatch, useSelector, TypedUseSelectorHook } from 'react-redux';
import { setSessionEndedHandler } from '../services/apiClient';
import authReducer, { sessionEnded } from './slices/authSlice';
import chatbotReducer from './slices/chatbotSlice';
import mapsReducer from './slices/mapsSlice';
import notificationsReducer from './slices/notificationsSlice';

export const store = configureStore({
  reducer: {
    auth: authReducer,
    chatbot: chatbotReducer,
    maps: mapsReducer,
    notifications: notificationsReducer,
  },
});

setSessionEndedHandler(() => store.dispatch(sessionEnded()));

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;

export const useAppDispatch = () => useDispatch<AppDispatch>();
export const useAppSelector: TypedUseSelectorHook<RootState> = useSelector;
