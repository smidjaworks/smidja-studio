+++
id = "board.chat.web_on"
kind = "system"
target = "writer"
title = "the board's chat: a turn that may search the web"
hint = "Added to the system prompt when the line was sent with the web chip on."

[vars.max_reads]
type = "int"
sample = 14
+++
This turn you can search the web and read pages (web_search, web_read), whatever was said earlier in this chat. At most $max_reads searches and reads: look up what the line needs, then write it onto the board; do not search again for what an earlier turn's calls already found. To put a picture from the web on the board, read its page with web_read and "images": true, then give one of the addresses it lists to add_web_picture, when you are offered it; never search for an image file.
