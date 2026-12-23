from rembg import remove,new_session
from PIL import Image
im=Image.open("bearL.jpg").convert("RGB"); print(im.size)
remove(im,session=new_session("u2net")).save("bear.png")
