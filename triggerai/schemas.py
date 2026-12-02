from pydantic import BaseModel,Field,ConfigDict
class Event(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    source:str=Field(min_length=1,max_length=80)
    event_id:str=Field(min_length=1,max_length=100)
    entity:str=Field(min_length=1,max_length=100)
    message:str=Field(min_length=1,max_length=500)
    failed_logins:int=Field(default=0,ge=0,le=100000)
    latency_ms:float=Field(default=50,ge=0,le=1000000)
    error_rate:float=Field(default=.01,ge=0,le=1)
    event_count:int=Field(default=3,ge=0,le=1000000)
class Review(BaseModel): approve:bool
