export interface UserProfile {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  role: 'citizen' | 'official' | 'admin';
  avatar: string | null;
  phone_number: string | null;
  address: string | null;
  bio: string | null;
}

export interface UserProfileUpdate {
  first_name: string;
  last_name: string;
  phone_number: string;
  address: string;
  bio: string;
  avatar?: File;
}
