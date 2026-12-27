# Nova TV · case study

[Español](#español) · [עברית](#עברית) · [Back to the profile](../../README.md)

Nova TV is a home screen for my own Android TV. It opens with the scene that fits the hour, shows today's calendar and keeps my apps and radio within reach of the remote.

I started it on 23 October 2026 and use it every day. This page describes version 1.9.0, from 19 December 2026. The source stays private because it is tied to my home.

![Nova TV menu with a focus card, five coloured sections and large remote-friendly tiles](../../assets/case-studies/nova-tv/menu.jpg)

*The menu. All data in these pictures is invented. The interface is in Spanish, and the city photo behind some screens is left out.*

## The problem

A television launcher is a list of apps. This one had to show the day at a glance too: reminders, a daily tip, radio and TV channels. Everything has to be readable from the sofa and work with the arrows on the remote.

## What I built

| Part | What it does |
| --- | --- |
| Android app | 20 Java files, about 3,000 lines, built without Gradle. It owns the remote, the notices and two persistent WebViews. |
| Screens | HTML, CSS and JavaScript bundled in the app: menu, morning, bedtime and wallpapers. |
| Home server | A Python service on my PC sends calendar, weather and media data over the local network. |
| Offline copy | The TV keeps the last state it received, so the screens still open when the PC sleeps. |

| Morning | Bedtime |
| --- | --- |
| ![Morning screen with weather, a short routine and three example events](../../assets/case-studies/nova-tv/morning.jpg) | ![Bedtime screen with the time, a sleeping penguin and two choices for the remote](../../assets/case-studies/nova-tv/bedtime.jpg) |

## Two hard problems

**Old data that looks current.** A cached appointment can stay on screen after it ends. Each value now carries the time it was captured, and the screen checks it again before drawing. Expired data says so. A script with 36 checks covers cold starts, failed refreshes, zero degrees and future dates.

**One remote, several layers.** The morning screen could stay behind the menu because the native app took the Back key before the page saw it. The page now tells the app when that layer is open, and Back closes the top layer first. I checked the fix on the real television.

## What I would do next

- Run it for several weeks and record every restart.
- Add English and Hebrew to the interface.
- Replace the home server with a setup that another person could install.

## Español

Nova TV es la pantalla de inicio de mi propia Android TV. Abre la escena que toca según la hora, enseña la agenda del día y deja mis apps y la radio a mano con el mando. La app es Java, las pantallas son HTML, CSS y JavaScript, y un servicio en Python en mi PC envía los datos por la red de casa. Lo más difícil fue no mostrar datos viejos como si fueran actuales y repartir el botón Atrás entre varias capas. Los datos de las imágenes son inventados.

## עברית

<p dir="rtl">Nova TV הוא מסך הבית של ה־Android TV שלי. הוא נפתח בסצנה שמתאימה לשעה, מציג את היומן של היום ומשאיר את האפליקציות והרדיו בהישג יד עם השלט. האפליקציה כתובה ב־Java, המסכים ב־HTML, CSS ו־JavaScript, ושירות Python במחשב שלי שולח את הנתונים ברשת הביתית. האתגרים הגדולים היו לא להציג מידע ישן כאילו הוא עדכני, ולחלק את כפתור החזרה בין כמה שכבות. כל הנתונים בתמונות מומצאים.</p>
