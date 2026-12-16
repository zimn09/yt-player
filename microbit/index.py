from microbit import *

uart.init(baudrate=115200)

while True:
    if button_a.is_pressed() and button_b.is_pressed():
        display.show("||")
        print("Pause")
        button_a.was_pressed()
        button_b.was_pressed()
        sleep(400)
        display.clear()

    elif button_a.was_pressed():
        display.show(Image.ARROW_W)
        print("Previous")
        sleep(150)
        display.clear()

    elif button_b.was_pressed():
        display.show(Image.ARROW_E)
        print("Next")
        sleep(150)
        display.clear()

    if accelerometer.was_gesture("shake"):
        display.scroll("S")
        print("Shuffle")
        sleep(200)
        display.clear()

    x = accelerometer.get_x()
    if x < -500:
        display.show("-")
        print("Volume_down")
        sleep(200)
        display.clear()

    elif x > 500:
        display.show("+")
        print("Volume_up")
        sleep(200)
        display.clear()

    sleep(50)