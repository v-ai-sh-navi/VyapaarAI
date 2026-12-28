import React,{useState}from'react';

export default function AuthRecovery({supabase,mode,email,onBack}){
 const[mail,setMail]=useState(email||'');
 const[password,setPassword]=useState('');
 const[confirm,setConfirm]=useState('');
 const[busy,setBusy]=useState(false);
 const[error,setError]=useState('');
 const[success,setSuccess]=useState('');
 const reset=async e=>{
  e.preventDefault();setError('');setSuccess('');
  try{setBusy(true);const{error}=await supabase.auth.resetPasswordForEmail(mail,{redirectTo:window.location.origin});if(error)throw error;setSuccess('Password reset link sent. Check your inbox and spam folder.');}
  catch(err){setError(err.message||'Unable to send reset email.');}finally{setBusy(false);}
 };
 const update=async e=>{
  e.preventDefault();setError('');setSuccess('');
  if(password.length<6){setError('Password must be at least 6 characters.');return;}
  if(password!==confirm){setError('Passwords do not match.');return;}
  try{setBusy(true);const{error}=await supabase.auth.updateUser({password});if(error)throw error;await supabase.auth.signOut();setSuccess('Password updated. You can now log in with your new password.');setPassword('');setConfirm('');}
  catch(err){setError(err.message||'Unable to update password.');}finally{setBusy(false);}
 };
 return <div className="auth-shell"><div className="auth-card"><div className="logo-mark">V</div><p className="eyebrow">PAYTM VYAAPAARAI</p><h1>{mode==='reset'?'Reset your password':'Choose a new password'}</h1><p className="muted">{mode==='reset'?'Enter your registered email address. We will send you a secure reset link.':'Set a new password for your merchant account.'}</p>
 {mode==='reset'?<form className="stack" onSubmit={reset}><label>Email<input type="email" value={mail} onChange={e=>setMail(e.target.value)} required/></label><button className="primary" disabled={busy}>{busy?'Sending…':'Send reset link'}</button></form>:<form className="stack" onSubmit={update}><label>New password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} minLength="6" required/></label><label>Confirm new password<input type="password" value={confirm} onChange={e=>setConfirm(e.target.value)} minLength="6" required/></label><button className="primary" disabled={busy}>{busy?'Updating…':'Update password'}</button></form>}
 {error&&<p className="error">{error}</p>}{success&&<p className="success">{success}</p>}<button className="link" onClick={onBack}>Back to log in</button></div></div>;
}
