import React, { useEffect } from 'react';
import { StatusBar } from 'react-native';
import { NavigationContainer } from '@react-navigation/native';
import { createStackNavigator } from '@react-navigation/stack';

// Screens
import DashboardScreen from './src/screens/DashboardScreen';
import EnrollmentScreen from './src/screens/EnrollmentScreen';
import VerificationScreen from './src/screens/VerificationScreen';
import LogsScreen from './src/screens/LogsScreen';

// Services
import DatabaseService from './src/services/DatabaseService';
import SyncService from './src/services/SyncService';

const Stack = createStackNavigator();

export default function App() {
  useEffect(() => {
    // 1. Initialize SQLite Database
    const setupDatabase = async () => {
      try {
        await DatabaseService.initDatabase();
      } catch (error) {
        console.error('Fatal: Could not configure offline SQLite database:', error);
      }
    };
    setupDatabase();

    // 2. Initialize NetInfo listener for automatic AWS synchronizations
    SyncService.initSyncListener();
  }, []);

  return (
    <NavigationContainer>
      <StatusBar barStyle="light-content" backgroundColor="#0b132b" />
      <Stack.Navigator
        initialRouteName="Dashboard"
        screenOptions={{
          headerStyle: {
            backgroundColor: '#0b132b',
            shadowColor: 'transparent',
            elevation: 0,
          },
          headerTintColor: '#e0a96d',
          headerTitleStyle: {
            fontWeight: 'bold',
            fontSize: 16,
            letterSpacing: 0.5,
          },
          cardStyle: { backgroundColor: '#0d1b2a' },
        }}
      >
        <Stack.Screen 
          name="Dashboard" 
          component={DashboardScreen} 
          options={{ title: 'NHAI DASHBOARD' }}
        />
        <Stack.Screen 
          name="Enrollment" 
          component={EnrollmentScreen} 
          options={{ title: 'NEW ENROLLMENT' }}
        />
        <Stack.Screen 
          name="Verification" 
          component={VerificationScreen} 
          options={{ title: 'IDENTITY CHECK' }}
        />
        <Stack.Screen 
          name="Logs" 
          component={LogsScreen} 
          options={{ title: 'AUDIT REGISTRY' }}
        />
      </Stack.Navigator>
    </NavigationContainer>
  );
}
