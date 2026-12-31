from panel.widgets import LiteralInput, RangeSlider


def test_range_slider_jslink_controls_value_change(document, comm):
    slider = RangeSlider(start=0, end=3.1415, value=(0.75, 1.5), step=0.01)
    controls = slider.controls(['value'], jslink=True)
    controls.get_root(document, comm=comm)
    value_input = controls.select(LiteralInput)[0]

    # Moving the slider makes the JS link write the new range to the text
    # input as a JSON string, which the frontend then syncs to Python.
    value_input._process_events({'value': '[0.75, 1.58]'})

    assert slider.value == (0.75, 1.58)
