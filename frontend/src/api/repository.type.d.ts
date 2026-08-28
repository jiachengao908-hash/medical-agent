declare namespace API {
  type Repository = {
    created_at: string
    file_name: string
    knowledge_scope: 'personal' | 'common'
    updated_at: string
    user_id: string
  }
}
