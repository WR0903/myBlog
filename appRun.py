from myApp import app

@app.context_processor
def inject_user():
    try:
        from myApp.user import User
        user = User.query.first()
        return dict(user=user)
    except Exception:
        return dict(user=None)
    

if __name__ == '__main__':
    app.run() 
